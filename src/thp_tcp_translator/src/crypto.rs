//! THP-TCP v1.0 session cryptography.
//!
//! This module owns ephemeral X25519, transcript-bound HKDF-SHA256, and
//! AES-256-GCM datagram state.  Wire framing and CBOR remain in `lib.rs`.

use aes_gcm::aead::{AeadInPlace, KeyInit};
use aes_gcm::{Aes256Gcm, Nonce, Tag};
use hkdf::Hkdf;
use rand_core::OsRng;
use sha2::{Digest, Sha256};
use x25519_dalek::{PublicKey, StaticSecret};

use super::{
    F_CONT, F_ENC, F_LAST, FRAGMENT_HEADER_LEN, FRAME_HEADER_LEN, FragmentHeader, Hello, HelloAck,
    Phase0Frame, ReassembledMessage, TOKEN_UPDATE, TranslateError, decode_fragment_header,
    decode_phase0_frame, encode_hello, encode_hello_ack, encode_phase0_frame,
};

pub const X25519_PUBLIC_KEY_LEN: usize = 32;
pub const AES256_KEY_LEN: usize = 32;
pub const NONCE_PREFIX_LEN: usize = 4;
pub const AEAD_NONCE_LEN: usize = 12;
pub const AEAD_TAG_LEN: usize = 16;
pub const KEY_ID_LEN: usize = 8;
pub const AEAD_OVERHEAD: usize = AEAD_NONCE_LEN + AEAD_TAG_LEN;

pub const KX_MODE_X25519: u64 = 1;
pub const KDF_MODE_HKDF_SHA256: u64 = 1;
pub const AEAD_MODE_AES_256_GCM: u64 = 1;
pub const CBOR_MODE_DETERMINISTIC: u64 = 1;
pub const CRYPTO_ACCEPTED: u64 = 1;

const LABEL_KEY_I_TO_R: &[u8] = b"THP-TCP key I->R";
const LABEL_KEY_R_TO_I: &[u8] = b"THP-TCP key R->I";
const LABEL_NONCE_I_TO_R: &[u8] = b"THP-TCP nonce I->R";
const LABEL_NONCE_R_TO_I: &[u8] = b"THP-TCP nonce R->I";
const LABEL_KEY_ID: &[u8] = b"THP-TCP key-id";

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum SessionRole {
    Initiator,
    Responder,
}

/// A newly generated per-session X25519 key pair.
pub struct EphemeralKeyPair {
    secret: StaticSecret,
    public_key: [u8; X25519_PUBLIC_KEY_LEN],
}

impl EphemeralKeyPair {
    pub fn generate() -> Self {
        let secret = StaticSecret::random_from_rng(OsRng);
        let public_key = PublicKey::from(&secret).to_bytes();
        Self { secret, public_key }
    }

    /// Construct a deterministic key pair for test vectors and interoperability
    /// fixtures. Production sessions should use [`Self::generate`].
    pub fn from_secret_bytes(secret_bytes: [u8; X25519_PUBLIC_KEY_LEN]) -> Self {
        let secret = StaticSecret::from(secret_bytes);
        let public_key = PublicKey::from(&secret).to_bytes();
        Self { secret, public_key }
    }

    pub fn public_key(&self) -> [u8; X25519_PUBLIC_KEY_LEN] {
        self.public_key
    }

    /// Derive both direction keys from the canonical HELLO/HELLO_ACK payloads.
    pub fn derive_session_keys(
        &self,
        role: SessionRole,
        hello: &Hello,
        hello_ack: &HelloAck,
    ) -> Result<SessionKeys, TranslateError> {
        validate_handshake(hello, hello_ack)?;

        let (local_public_key, peer_public_key) = match role {
            SessionRole::Initiator => (hello.kx_pub, hello_ack.kx_pub),
            SessionRole::Responder => (hello_ack.kx_pub, hello.kx_pub),
        };
        if local_public_key != self.public_key {
            return Err(TranslateError::InvalidKeyMaterial);
        }

        let hello_bytes = encode_hello(hello)?;
        let hello_ack_bytes = encode_hello_ack(hello_ack)?;
        let context_id =
            u32::try_from(hello.context_id).map_err(|_| TranslateError::InvalidCryptoParameters)?;
        let transcript_hash =
            transcript_hash(&hello_bytes, &hello_ack_bytes, context_id, &hello.dict_hash);

        let peer_public_key = PublicKey::from(peer_public_key);
        let shared_secret = self.secret.diffie_hellman(&peer_public_key);
        if shared_secret.as_bytes().iter().all(|byte| *byte == 0) {
            return Err(TranslateError::InvalidKeyMaterial);
        }

        derive_keys(shared_secret.as_bytes(), &transcript_hash, role)
    }
}

/// Directional session state. Sending and receiving sequence state is kept in
/// the same object so a caller cannot accidentally reuse a nonce.
#[derive(Clone)]
pub struct SessionKeys {
    send_key: [u8; AES256_KEY_LEN],
    recv_key: [u8; AES256_KEY_LEN],
    send_nonce_prefix: [u8; NONCE_PREFIX_LEN],
    recv_nonce_prefix: [u8; NONCE_PREFIX_LEN],
    key_id: [u8; KEY_ID_LEN],
    next_send_seq: u64,
    next_recv_seq: u64,
}

impl SessionKeys {
    pub fn key_id(&self) -> [u8; KEY_ID_LEN] {
        self.key_id
    }

    pub fn next_send_seq(&self) -> u64 {
        self.next_send_seq
    }

    pub fn next_recv_seq(&self) -> u64 {
        self.next_recv_seq
    }

    /// Encrypt a plaintext payload into `[nonce || ciphertext || tag]`.
    pub fn encrypt(
        &mut self,
        token: u8,
        flags: u8,
        context_id: u32,
        plaintext: &[u8],
    ) -> Result<Vec<u8>, TranslateError> {
        validate_encryption_flags(flags)?;
        if plaintext.len() > u16::MAX as usize {
            return Err(TranslateError::InvalidLength);
        }
        let seq = self.next_send_seq;
        if seq == u64::MAX {
            return Err(TranslateError::SequenceExhausted);
        }
        let nonce = make_nonce(self.send_nonce_prefix, seq)?;
        let aad = make_aad(
            token,
            flags,
            plaintext.len() as u16,
            context_id,
            self.key_id,
        );

        let cipher = Aes256Gcm::new_from_slice(&self.send_key)
            .map_err(|_| TranslateError::InvalidCryptoParameters)?;
        let mut ciphertext = plaintext.to_vec();
        let tag = cipher
            .encrypt_in_place_detached(Nonce::from_slice(&nonce), &aad, &mut ciphertext)
            .map_err(|_| TranslateError::AeadTagFailure)?;

        let mut envelope = Vec::with_capacity(AEAD_OVERHEAD + ciphertext.len());
        envelope.extend_from_slice(&nonce);
        envelope.extend_from_slice(&ciphertext);
        envelope.extend_from_slice(tag.as_slice());
        self.next_send_seq = seq
            .checked_add(1)
            .ok_or(TranslateError::SequenceExhausted)?;
        Ok(envelope)
    }

    /// Decrypt an envelope using this session's current key id.
    pub fn decrypt(
        &mut self,
        token: u8,
        flags: u8,
        context_id: u32,
        envelope: &[u8],
    ) -> Result<Vec<u8>, TranslateError> {
        self.decrypt_with_key_id(token, flags, context_id, self.key_id, envelope)
    }

    /// Decrypt after the transport has selected a session by its advertised
    /// key id. A mismatch is rejected before any nonce state is changed.
    pub fn decrypt_with_key_id(
        &mut self,
        token: u8,
        flags: u8,
        context_id: u32,
        key_id: [u8; KEY_ID_LEN],
        envelope: &[u8],
    ) -> Result<Vec<u8>, TranslateError> {
        validate_encryption_flags(flags)?;
        if key_id != self.key_id {
            return Err(TranslateError::UnknownKeyId);
        }
        if envelope.len() < AEAD_OVERHEAD {
            return Err(TranslateError::InvalidEnvelope);
        }

        let nonce_bytes = &envelope[..AEAD_NONCE_LEN];
        if nonce_bytes[..NONCE_PREFIX_LEN] != self.recv_nonce_prefix {
            return Err(TranslateError::InvalidEnvelope);
        }
        let mut seq_bytes = [0u8; 8];
        seq_bytes.copy_from_slice(&nonce_bytes[NONCE_PREFIX_LEN..]);
        let seq = u64::from_be_bytes(seq_bytes);
        if seq == u64::MAX {
            return Err(TranslateError::SequenceExhausted);
        }
        if seq < self.next_recv_seq {
            return Err(TranslateError::NonceReuse);
        }

        let ciphertext_end = envelope.len() - AEAD_TAG_LEN;
        let ciphertext = &envelope[AEAD_NONCE_LEN..ciphertext_end];
        let tag = Tag::from_slice(&envelope[ciphertext_end..]);
        let plaintext_len = ciphertext.len();
        if plaintext_len > u16::MAX as usize {
            return Err(TranslateError::InvalidLength);
        }
        let aad = make_aad(token, flags, plaintext_len as u16, context_id, self.key_id);
        let cipher = Aes256Gcm::new_from_slice(&self.recv_key)
            .map_err(|_| TranslateError::InvalidCryptoParameters)?;
        let mut plaintext = ciphertext.to_vec();
        cipher
            .decrypt_in_place_detached(Nonce::from_slice(nonce_bytes), &aad, &mut plaintext, tag)
            .map_err(|_| TranslateError::AeadTagFailure)?;

        self.next_recv_seq = seq
            .checked_add(1)
            .ok_or(TranslateError::SequenceExhausted)?;
        Ok(plaintext)
    }

    /// Encrypt a complete non-fragmented Phase0 frame. The envelope is placed
    /// in the on-wire PAYLOAD while the plaintext length remains authenticated
    /// through the v1.0 AAD contract.
    pub fn encrypt_phase0_frame(
        &mut self,
        token: u8,
        context_id: u32,
        plaintext: &[u8],
    ) -> Result<Vec<u8>, TranslateError> {
        let flags = F_ENC;
        let envelope = self.encrypt(token, flags, context_id, plaintext)?;
        encode_phase0_frame(token, flags, &envelope)
    }

    /// Decrypt a complete non-fragmented encrypted Phase0 frame.
    pub fn decrypt_phase0_frame(
        &mut self,
        context_id: u32,
        frame_bytes: &[u8],
    ) -> Result<(u8, Vec<u8>), TranslateError> {
        let frame = decode_phase0_frame(frame_bytes)?;
        if frame.flags != F_ENC {
            return Err(TranslateError::InvalidFlags);
        }
        let plaintext = self.decrypt(frame.token, frame.flags, context_id, &frame.payload)?;
        Ok((frame.token, plaintext))
    }

    /// Encrypt a logical message into `F_ENC|F_CONT` fragments. The fragment
    /// header stays in cleartext while each fragment data section gets its own
    /// AEAD envelope and nonce sequence number.
    pub fn encrypt_fragmented_phase0_message(
        &mut self,
        token: u8,
        context_id: u32,
        plaintext: &[u8],
        msg_id: [u8; 16],
        max_datagram: usize,
    ) -> Result<Vec<Vec<u8>>, TranslateError> {
        if plaintext.len() + FRAME_HEADER_LEN + AEAD_OVERHEAD <= max_datagram {
            return Ok(vec![
                self.encrypt_phase0_frame(token, context_id, plaintext)?,
            ]);
        }
        let overhead = FRAME_HEADER_LEN + FRAGMENT_HEADER_LEN + AEAD_OVERHEAD;
        if max_datagram < overhead + 1 {
            return Err(TranslateError::FragmentTooSmall);
        }
        let chunk_capacity = max_datagram - overhead;
        let part_total = plaintext.len().div_ceil(chunk_capacity);
        if part_total == 0 || part_total > u8::MAX as usize {
            return Err(TranslateError::InvalidLength);
        }

        let mut frames = Vec::with_capacity(part_total);
        for (part_no, chunk) in plaintext.chunks(chunk_capacity).enumerate() {
            let mut flags = F_ENC | F_CONT;
            if part_no + 1 == part_total {
                flags |= F_LAST;
            }
            let envelope = self.encrypt(TOKEN_UPDATE, flags, context_id, chunk)?;
            let header = FragmentHeader {
                msg_id,
                part_no: part_no as u8,
                part_total: part_total as u8,
                orig_token: token,
            };
            let mut payload = Vec::with_capacity(FRAGMENT_HEADER_LEN + envelope.len());
            payload.extend_from_slice(&header.msg_id);
            payload.push(header.part_no);
            payload.push(header.part_total);
            payload.push(header.orig_token);
            payload.extend_from_slice(&envelope);
            frames.push(encode_phase0_frame(TOKEN_UPDATE, flags, &payload)?);
        }
        Ok(frames)
    }

    /// Decrypt ordered `F_ENC|F_CONT` fragments and return their reassembled
    /// plaintext. Receiver sequence state is committed only after every
    /// fragment authenticates and the complete set reassembles successfully.
    pub fn decrypt_fragmented_phase0_message(
        &mut self,
        context_id: u32,
        frames: &[Phase0Frame],
    ) -> Result<ReassembledMessage, TranslateError> {
        let first = frames.first().ok_or(TranslateError::FragmentIncomplete)?;
        if first.token != TOKEN_UPDATE || (first.flags & (F_ENC | F_CONT)) != (F_ENC | F_CONT) {
            return Err(TranslateError::FragmentInvalid);
        }
        let first_header = decode_fragment_header(&first.payload)?;
        let part_total = first_header.part_total as usize;
        let mut seen = vec![false; part_total];
        for frame in frames {
            if frame.token != TOKEN_UPDATE
                || (frame.flags & (F_ENC | F_CONT)) != (F_ENC | F_CONT)
                || (frame.flags & F_ENC) != (first.flags & F_ENC)
            {
                return Err(TranslateError::FragmentMismatch);
            }
            let header = decode_fragment_header(&frame.payload)?;
            if header.msg_id != first_header.msg_id
                || header.part_total as usize != part_total
                || header.orig_token != first_header.orig_token
            {
                return Err(TranslateError::FragmentMismatch);
            }
            let index = header.part_no as usize;
            if seen[index] {
                return Err(TranslateError::FragmentDuplicate);
            }
            seen[index] = true;
            if frame.payload.len() <= FRAGMENT_HEADER_LEN + AEAD_OVERHEAD {
                return Err(TranslateError::InvalidEnvelope);
            }
        }

        let mut staged = self.clone();
        let mut decrypted_frames = Vec::with_capacity(frames.len());
        for frame in frames {
            let header = decode_fragment_header(&frame.payload)?;
            let plaintext = staged.decrypt(
                TOKEN_UPDATE,
                frame.flags,
                context_id,
                &frame.payload[FRAGMENT_HEADER_LEN..],
            )?;
            let mut payload = Vec::with_capacity(FRAGMENT_HEADER_LEN + plaintext.len());
            payload.extend_from_slice(&header.msg_id);
            payload.push(header.part_no);
            payload.push(header.part_total);
            payload.push(header.orig_token);
            payload.extend_from_slice(&plaintext);
            decrypted_frames.push(Phase0Frame {
                token: TOKEN_UPDATE,
                flags: frame.flags,
                payload,
            });
        }
        let message = super::reassemble_phase0_fragments(&decrypted_frames)?;
        *self = staged;
        Ok(message)
    }
}

fn validate_handshake(hello: &Hello, hello_ack: &HelloAck) -> Result<(), TranslateError> {
    if hello.kx_mode != super::crypto::KX_MODE_X25519
        || hello.kdf_mode != super::crypto::KDF_MODE_HKDF_SHA256
        || hello.aead_mode != super::crypto::AEAD_MODE_AES_256_GCM
        || hello.enc_suite != super::crypto::AEAD_MODE_AES_256_GCM
        || hello.cbor_mode != super::crypto::CBOR_MODE_DETERMINISTIC
    {
        return Err(TranslateError::InvalidCryptoParameters);
    }
    if hello_ack.accept_crypto != super::crypto::CRYPTO_ACCEPTED {
        return Err(TranslateError::CryptoNotAccepted);
    }
    Ok(())
}

fn derive_keys(
    shared_secret: &[u8; 32],
    transcript_hash: &[u8; 32],
    role: SessionRole,
) -> Result<SessionKeys, TranslateError> {
    let hkdf = Hkdf::<Sha256>::new(Some(transcript_hash), shared_secret);
    let mut key_i_to_r = [0u8; AES256_KEY_LEN];
    let mut key_r_to_i = [0u8; AES256_KEY_LEN];
    let mut nonce_i_to_r = [0u8; NONCE_PREFIX_LEN];
    let mut nonce_r_to_i = [0u8; NONCE_PREFIX_LEN];
    let mut key_id = [0u8; KEY_ID_LEN];
    hkdf.expand(LABEL_KEY_I_TO_R, &mut key_i_to_r)
        .map_err(|_| TranslateError::InvalidCryptoParameters)?;
    hkdf.expand(LABEL_KEY_R_TO_I, &mut key_r_to_i)
        .map_err(|_| TranslateError::InvalidCryptoParameters)?;
    hkdf.expand(LABEL_NONCE_I_TO_R, &mut nonce_i_to_r)
        .map_err(|_| TranslateError::InvalidCryptoParameters)?;
    hkdf.expand(LABEL_NONCE_R_TO_I, &mut nonce_r_to_i)
        .map_err(|_| TranslateError::InvalidCryptoParameters)?;
    hkdf.expand(LABEL_KEY_ID, &mut key_id)
        .map_err(|_| TranslateError::InvalidCryptoParameters)?;

    let (send_key, recv_key, send_nonce_prefix, recv_nonce_prefix) = match role {
        SessionRole::Initiator => (key_i_to_r, key_r_to_i, nonce_i_to_r, nonce_r_to_i),
        SessionRole::Responder => (key_r_to_i, key_i_to_r, nonce_r_to_i, nonce_i_to_r),
    };
    Ok(SessionKeys {
        send_key,
        recv_key,
        send_nonce_prefix,
        recv_nonce_prefix,
        key_id,
        next_send_seq: 0,
        next_recv_seq: 0,
    })
}

pub fn transcript_hash(
    hello_cbor: &[u8],
    hello_ack_cbor: &[u8],
    context_id: u32,
    dict_hash: &[u8],
) -> [u8; 32] {
    let mut hasher = Sha256::new();
    hasher.update(hello_cbor);
    hasher.update(hello_ack_cbor);
    hasher.update(context_id.to_be_bytes());
    hasher.update(dict_hash);
    hasher.finalize().into()
}

fn make_nonce(
    prefix: [u8; NONCE_PREFIX_LEN],
    seq: u64,
) -> Result<[u8; AEAD_NONCE_LEN], TranslateError> {
    let mut nonce = [0u8; AEAD_NONCE_LEN];
    nonce[..NONCE_PREFIX_LEN].copy_from_slice(&prefix);
    nonce[NONCE_PREFIX_LEN..].copy_from_slice(&seq.to_be_bytes());
    Ok(nonce)
}

fn make_aad(
    token: u8,
    flags: u8,
    plaintext_len: u16,
    context_id: u32,
    key_id: [u8; KEY_ID_LEN],
) -> [u8; 16] {
    let mut aad = [0u8; 16];
    aad[0] = token;
    aad[1] = flags;
    aad[2..4].copy_from_slice(&plaintext_len.to_be_bytes());
    aad[4..8].copy_from_slice(&context_id.to_be_bytes());
    aad[8..].copy_from_slice(&key_id);
    aad
}

fn validate_encryption_flags(flags: u8) -> Result<(), TranslateError> {
    if flags & F_ENC == 0 {
        return Err(TranslateError::InvalidFlags);
    }
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;

    fn handshake(
        initiator: &EphemeralKeyPair,
        responder: &EphemeralKeyPair,
        dict_hash: Vec<u8>,
    ) -> (Hello, HelloAck) {
        (
            Hello {
                proto_ver: 1,
                token_table_ver: 1,
                context_id: 0x0102_0304,
                dict_hash,
                max_datagram: 1200,
                enc_suite: AEAD_MODE_AES_256_GCM,
                cbor_mode: CBOR_MODE_DETERMINISTIC,
                kx_pub: initiator.public_key(),
                kx_mode: KX_MODE_X25519,
                kdf_mode: KDF_MODE_HKDF_SHA256,
                aead_mode: AEAD_MODE_AES_256_GCM,
                key_id_hint: None,
            },
            HelloAck {
                kx_pub: responder.public_key(),
                accept_max_datagram: 1200,
                accept_crypto: CRYPTO_ACCEPTED,
            },
        )
    }

    #[test]
    fn x25519_hkdf_derives_matching_directional_sessions() {
        let initiator = EphemeralKeyPair::from_secret_bytes([1; 32]);
        let responder = EphemeralKeyPair::from_secret_bytes([2; 32]);
        let (hello, hello_ack) = handshake(&initiator, &responder, vec![0xaa; 32]);

        let initiator_keys = initiator
            .derive_session_keys(SessionRole::Initiator, &hello, &hello_ack)
            .unwrap();
        let responder_keys = responder
            .derive_session_keys(SessionRole::Responder, &hello, &hello_ack)
            .unwrap();
        assert_eq!(initiator_keys.key_id(), responder_keys.key_id());
        assert_eq!(initiator_keys.next_send_seq(), 0);
        assert_eq!(responder_keys.next_recv_seq(), 0);
    }

    #[test]
    fn encryption_decryption_and_nonce_reuse_detection() {
        let initiator = EphemeralKeyPair::from_secret_bytes([3; 32]);
        let responder = EphemeralKeyPair::from_secret_bytes([4; 32]);
        let (hello, hello_ack) = handshake(&initiator, &responder, vec![0xbb; 32]);
        let mut sender = initiator
            .derive_session_keys(SessionRole::Initiator, &hello, &hello_ack)
            .unwrap();
        let mut receiver = responder
            .derive_session_keys(SessionRole::Responder, &hello, &hello_ack)
            .unwrap();

        let envelope = sender
            .encrypt(0x0b, F_ENC, 0x0102_0304, b"payload")
            .unwrap();
        assert_eq!(
            receiver.decrypt(0x0b, F_ENC, 0x0102_0304, &envelope),
            Ok(b"payload".to_vec())
        );
        assert_eq!(
            receiver.decrypt(0x0b, F_ENC, 0x0102_0304, &envelope),
            Err(TranslateError::NonceReuse)
        );
    }

    #[test]
    fn encrypted_phase0_frame_roundtrip_and_flag_rejection() {
        let initiator = EphemeralKeyPair::from_secret_bytes([13; 32]);
        let responder = EphemeralKeyPair::from_secret_bytes([14; 32]);
        let (hello, hello_ack) = handshake(&initiator, &responder, vec![0xee; 32]);
        let mut sender = initiator
            .derive_session_keys(SessionRole::Initiator, &hello, &hello_ack)
            .unwrap();
        let mut receiver = responder
            .derive_session_keys(SessionRole::Responder, &hello, &hello_ack)
            .unwrap();

        let frame = sender
            .encrypt_phase0_frame(0x0b, 0x0102_0304, b"phase0-payload")
            .unwrap();
        assert_eq!(frame[0], 0x0b);
        assert_eq!(frame[1], F_ENC);
        assert_eq!(
            receiver.decrypt_phase0_frame(0x0102_0304, &frame),
            Ok((0x0b, b"phase0-payload".to_vec()))
        );

        let mut unencrypted = frame;
        unencrypted[1] = 0;
        assert_eq!(
            receiver.decrypt_phase0_frame(0x0102_0304, &unencrypted),
            Err(TranslateError::InvalidFlags)
        );
    }

    #[test]
    fn encrypted_fragmented_phase0_roundtrip() {
        let initiator = EphemeralKeyPair::from_secret_bytes([15; 32]);
        let responder = EphemeralKeyPair::from_secret_bytes([16; 32]);
        let (hello, hello_ack) = handshake(&initiator, &responder, vec![0xab; 32]);
        let mut sender = initiator
            .derive_session_keys(SessionRole::Initiator, &hello, &hello_ack)
            .unwrap();
        let mut receiver = responder
            .derive_session_keys(SessionRole::Responder, &hello, &hello_ack)
            .unwrap();
        let original: Vec<u8> = (0..180).map(|value| value as u8).collect();

        let frames = sender
            .encrypt_fragmented_phase0_message(0x0b, 0x0102_0304, &original, [0x52; 16], 64)
            .unwrap();
        assert!(frames.len() > 1);
        let decoded: Vec<Phase0Frame> = frames
            .iter()
            .map(|frame| decode_phase0_frame(frame).unwrap())
            .collect();
        assert!(
            decoded
                .iter()
                .all(|frame| frame.payload.len() + FRAME_HEADER_LEN <= 64)
        );
        assert!(decoded.iter().all(|frame| frame.token == TOKEN_UPDATE
            && (frame.flags & (F_ENC | F_CONT)) == (F_ENC | F_CONT)));
        assert_eq!(decoded.last().unwrap().flags & F_LAST, F_LAST);

        let message = receiver
            .decrypt_fragmented_phase0_message(0x0102_0304, &decoded)
            .unwrap();
        assert_eq!(message.token, 0x0b);
        assert_eq!(message.flags, F_ENC);
        assert_eq!(message.payload, original);
        assert_eq!(receiver.next_recv_seq(), frames.len() as u64);
    }

    #[test]
    fn encrypted_fragment_tamper_does_not_advance_receiver() {
        let initiator = EphemeralKeyPair::from_secret_bytes([17; 32]);
        let responder = EphemeralKeyPair::from_secret_bytes([18; 32]);
        let (hello, hello_ack) = handshake(&initiator, &responder, vec![0xcd; 32]);
        let mut sender = initiator
            .derive_session_keys(SessionRole::Initiator, &hello, &hello_ack)
            .unwrap();
        let mut receiver = responder
            .derive_session_keys(SessionRole::Responder, &hello, &hello_ack)
            .unwrap();
        let original = vec![0x5a; 180];
        let encoded = sender
            .encrypt_fragmented_phase0_message(0x0b, 0x0102_0304, &original, [0x62; 16], 64)
            .unwrap();
        let mut tampered = encoded.clone();
        tampered[1][FRAME_HEADER_LEN + FRAGMENT_HEADER_LEN + AEAD_NONCE_LEN] ^= 1;
        let tampered_frames: Vec<Phase0Frame> = tampered
            .iter()
            .map(|frame| decode_phase0_frame(frame).unwrap())
            .collect();
        assert_eq!(
            receiver.decrypt_fragmented_phase0_message(0x0102_0304, &tampered_frames),
            Err(TranslateError::AeadTagFailure)
        );
        assert_eq!(receiver.next_recv_seq(), 0);

        let frames: Vec<Phase0Frame> = encoded
            .iter()
            .map(|frame| decode_phase0_frame(frame).unwrap())
            .collect();
        assert_eq!(
            receiver
                .decrypt_fragmented_phase0_message(0x0102_0304, &frames)
                .unwrap()
                .payload,
            original
        );
    }

    #[test]
    fn aad_tampering_is_rejected_without_advancing_receiver() {
        let initiator = EphemeralKeyPair::from_secret_bytes([5; 32]);
        let responder = EphemeralKeyPair::from_secret_bytes([6; 32]);
        let (hello, hello_ack) = handshake(&initiator, &responder, vec![0xcc; 32]);
        let mut sender = initiator
            .derive_session_keys(SessionRole::Initiator, &hello, &hello_ack)
            .unwrap();
        let mut receiver = responder
            .derive_session_keys(SessionRole::Responder, &hello, &hello_ack)
            .unwrap();
        let envelope = sender
            .encrypt(0x0b, F_ENC, 0x0102_0304, b"payload")
            .unwrap();

        assert_eq!(
            receiver.decrypt(0x0c, F_ENC, 0x0102_0304, &envelope),
            Err(TranslateError::AeadTagFailure)
        );
        assert_eq!(receiver.next_recv_seq(), 0);
        assert_eq!(
            receiver.decrypt(0x0b, F_ENC, 0x0102_0304, &envelope),
            Ok(b"payload".to_vec())
        );
    }

    #[test]
    fn rekey_changes_key_id_and_invalidates_old_key() {
        let initiator_old = EphemeralKeyPair::from_secret_bytes([7; 32]);
        let responder_old = EphemeralKeyPair::from_secret_bytes([8; 32]);
        let (hello_old, ack_old) = handshake(&initiator_old, &responder_old, vec![0xdd; 32]);
        let mut old_sender = initiator_old
            .derive_session_keys(SessionRole::Initiator, &hello_old, &ack_old)
            .unwrap();

        let initiator_new = EphemeralKeyPair::from_secret_bytes([9; 32]);
        let responder_new = EphemeralKeyPair::from_secret_bytes([10; 32]);
        let (hello_new, ack_new) = handshake(&initiator_new, &responder_new, vec![0xdd; 32]);
        let mut new_receiver = responder_new
            .derive_session_keys(SessionRole::Responder, &hello_new, &ack_new)
            .unwrap();
        assert_ne!(old_sender.key_id(), new_receiver.key_id());

        let old_envelope = old_sender
            .encrypt(0x0b, F_ENC, 0x0102_0304, b"old")
            .unwrap();
        assert!(matches!(
            new_receiver.decrypt(0x0b, F_ENC, 0x0102_0304, &old_envelope),
            Err(TranslateError::AeadTagFailure | TranslateError::InvalidEnvelope)
        ));
        assert_eq!(
            new_receiver.decrypt_with_key_id(
                0x0b,
                F_ENC,
                0x0102_0304,
                old_sender.key_id(),
                &old_envelope,
            ),
            Err(TranslateError::UnknownKeyId)
        );
    }
}
