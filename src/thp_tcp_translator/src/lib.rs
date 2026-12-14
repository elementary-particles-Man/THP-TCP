use std::fmt;

mod crypto;

pub use crypto::{EphemeralKeyPair, SessionKeys, SessionRole};
pub use pageindex2gpt_core::{
    ThpDictPack, ThpDictPackError, ThpDictPackHeader, ThpDictPackRawInput,
};

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct Header {
    pub message_type: u8,
    pub payload_length: u32,
    pub timestamp_ns: u64,
    pub message_id: [u8; 16],
    pub emotion_tag: u8,
    pub emotion_score: u8,
    pub intent: u8,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum TranslateError {
    InvalidLength,
    InvalidMaxDatagram,
    FrameLengthMismatch,
    InvalidFlags,
    FragmentTooSmall,
    FragmentInvalid,
    FragmentMismatch,
    FragmentDuplicate,
    FragmentIncomplete,
    InvalidCbor,
    InvalidBootstrapToken,
    Utf8Error,
    CryptoNotAccepted,
    InvalidCryptoParameters,
    InvalidKeyMaterial,
    InvalidEnvelope,
    InvalidDictPack,
    AeadTagFailure,
    UnknownKeyId,
    NonceReuse,
    SequenceExhausted,
}

impl fmt::Display for TranslateError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            TranslateError::InvalidLength => write!(f, "invalid length"),
            TranslateError::InvalidMaxDatagram => write!(f, "invalid max_datagram"),
            TranslateError::FrameLengthMismatch => write!(f, "frame length mismatch"),
            TranslateError::InvalidFlags => write!(f, "invalid phase0 flags"),
            TranslateError::FragmentTooSmall => {
                write!(f, "max_datagram is too small for a fragment")
            }
            TranslateError::FragmentInvalid => write!(f, "invalid fragment header"),
            TranslateError::FragmentMismatch => write!(f, "fragment metadata mismatch"),
            TranslateError::FragmentDuplicate => write!(f, "duplicate fragment"),
            TranslateError::FragmentIncomplete => write!(f, "fragment set is incomplete"),
            TranslateError::InvalidCbor => write!(f, "invalid or non-canonical CBOR"),
            TranslateError::InvalidBootstrapToken => write!(f, "invalid bootstrap token"),
            TranslateError::Utf8Error => write!(f, "utf8 decode error"),
            TranslateError::CryptoNotAccepted => write!(f, "crypto was not accepted"),
            TranslateError::InvalidCryptoParameters => write!(f, "invalid crypto parameters"),
            TranslateError::InvalidKeyMaterial => write!(f, "invalid X25519 key material"),
            TranslateError::InvalidEnvelope => write!(f, "invalid AEAD envelope"),
            TranslateError::InvalidDictPack => write!(f, "invalid THP-DICT-PACK"),
            TranslateError::AeadTagFailure => write!(f, "AEAD tag verification failed"),
            TranslateError::UnknownKeyId => write!(f, "unknown key id"),
            TranslateError::NonceReuse => write!(f, "nonce reuse or replay detected"),
            TranslateError::SequenceExhausted => write!(f, "nonce sequence exhausted"),
        }
    }
}

pub struct Frame {
    pub header: Header,
    pub payload: Vec<u8>,
}

pub const TOKEN_LIVE_STATE_DELTA: u8 = 0x0b;
pub const TOKEN_UPDATE: u8 = 0x13;
pub const TOKEN_HELLO: u8 = 0x01;
pub const TOKEN_HELLO_ACK: u8 = 0x02;
pub const TOKEN_DICT_SNAPSHOT: u8 = 0x03;
pub const TOKEN_DICT_ACK: u8 = 0x04;
pub const FRAME_HEADER_LEN: usize = 4;
pub const F_CONT: u8 = 0x80;
pub const F_LAST: u8 = 0x40;
pub const F_ENC: u8 = 0x01;
pub const FRAGMENT_HEADER_LEN: usize = 19;

#[derive(Clone, Debug, PartialEq, Eq)]
pub struct Phase0Frame {
    pub token: u8,
    pub flags: u8,
    pub payload: Vec<u8>,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct FragmentHeader {
    pub msg_id: [u8; 16],
    pub part_no: u8,
    pub part_total: u8,
    pub orig_token: u8,
}

#[derive(Clone, Debug, PartialEq, Eq)]
pub struct ReassembledMessage {
    pub token: u8,
    pub flags: u8,
    pub msg_id: [u8; 16],
    pub payload: Vec<u8>,
}

#[derive(Clone, Debug, PartialEq, Eq)]
pub struct LiveStateDelta {
    pub state_id: Vec<u8>,
    pub delta_seq: u16,
    pub intent: Option<u8>,
    pub confidence: Option<u8>,
    pub urgency: Option<u8>,
    pub risk: Option<u8>,
    pub affect_tag: Option<u8>,
    pub affect_score: Option<u8>,
    pub contradiction_pressure: Option<u8>,
    pub novelty: Option<u8>,
    pub trust_delta: Option<i8>,
    pub repair_request: Option<u8>,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct PayloadComparison {
    pub text_bytes: usize,
    pub json_bytes: usize,
    pub thp_tcp_bytes: usize,
}

/// The deterministic HELLO payload, including the v1.0 crypto capabilities.
#[derive(Clone, Debug, PartialEq, Eq)]
pub struct Hello {
    pub proto_ver: u64,
    pub token_table_ver: u64,
    pub context_id: u64,
    pub dict_hash: Vec<u8>,
    pub max_datagram: u64,
    pub enc_suite: u64,
    pub cbor_mode: u64,
    pub kx_pub: [u8; 32],
    pub kx_mode: u64,
    pub kdf_mode: u64,
    pub aead_mode: u64,
    pub key_id_hint: Option<Vec<u8>>,
}

/// The deterministic HELLO_ACK payload, including the responder key exchange
/// public key and explicit crypto acceptance.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct HelloAck {
    pub kx_pub: [u8; 32],
    pub accept_max_datagram: u64,
    pub accept_crypto: u64,
}

#[derive(Clone, Debug, PartialEq, Eq)]
pub struct DictSnapshot {
    pub context_id: u64,
    pub dict_seq: u64,
    pub dict_total: u64,
    pub dict_chunk: Vec<u8>,
}

#[derive(Clone, Debug, PartialEq, Eq)]
pub struct DictAck {
    pub context_id: u64,
    pub dict_hash: Vec<u8>,
    pub status: u64,
}

#[derive(Clone, Debug, PartialEq, Eq)]
pub enum BootstrapMessage {
    Hello(Hello),
    HelloAck(HelloAck),
    DictSnapshot(DictSnapshot),
    DictAck(DictAck),
}

pub const DEFAULT_MAX_DATAGRAM: u64 = 1200;
pub const HELLO_ACK_ACCEPT_MAX_DATAGRAM_KEY: u64 = 64;
pub const HELLO_ACK_KX_PUB_KEY: u64 = 7;
pub const HELLO_ACK_ACCEPT_CRYPTO_KEY: u64 = 65;
pub const HELLO_KEY_ID_HINT_KEY: u64 = 64;

pub fn encode_hello(hello: &Hello) -> Result<Vec<u8>, TranslateError> {
    validate_max_datagram(hello.max_datagram)?;
    let field_count = 11 + usize::from(hello.key_id_hint.is_some());
    let mut out = Vec::with_capacity(80 + hello.dict_hash.len());
    cbor_push_type_len(&mut out, 5, field_count as u64);
    cbor_push_uint(&mut out, 0);
    cbor_push_uint(&mut out, hello.proto_ver);
    cbor_push_uint(&mut out, 1);
    cbor_push_uint(&mut out, hello.token_table_ver);
    cbor_push_uint(&mut out, 2);
    cbor_push_uint(&mut out, hello.context_id);
    cbor_push_uint(&mut out, 3);
    cbor_push_bytes(&mut out, &hello.dict_hash);
    cbor_push_uint(&mut out, 4);
    cbor_push_uint(&mut out, hello.max_datagram);
    cbor_push_uint(&mut out, 5);
    cbor_push_uint(&mut out, hello.enc_suite);
    cbor_push_uint(&mut out, 6);
    cbor_push_uint(&mut out, hello.cbor_mode);
    cbor_push_uint(&mut out, 7);
    cbor_push_bytes(&mut out, &hello.kx_pub);
    cbor_push_uint(&mut out, 8);
    cbor_push_uint(&mut out, hello.kx_mode);
    cbor_push_uint(&mut out, 9);
    cbor_push_uint(&mut out, hello.kdf_mode);
    cbor_push_uint(&mut out, 10);
    cbor_push_uint(&mut out, hello.aead_mode);
    if let Some(key_id_hint) = &hello.key_id_hint {
        cbor_push_uint(&mut out, HELLO_KEY_ID_HINT_KEY);
        cbor_push_bytes(&mut out, key_id_hint);
    }
    Ok(out)
}

pub fn decode_hello(bytes: &[u8]) -> Result<Hello, TranslateError> {
    let mut reader = CborReader::new(bytes);
    let field_count = reader.read_map_len()?;
    let mut seen = [false; 11];
    let mut previous_key = None;
    let mut hello = Hello {
        proto_ver: 0,
        token_table_ver: 0,
        context_id: 0,
        dict_hash: Vec::new(),
        max_datagram: 0,
        enc_suite: 0,
        cbor_mode: 0,
        kx_pub: [0; 32],
        kx_mode: 0,
        kdf_mode: 0,
        aead_mode: 0,
        key_id_hint: None,
    };

    for _ in 0..field_count {
        let key = reader.read_uint()?;
        validate_map_key_order(&mut previous_key, key)?;
        match key {
            0 => {
                mark_seen(&mut seen, 0)?;
                hello.proto_ver = reader.read_uint()?;
            }
            1 => {
                mark_seen(&mut seen, 1)?;
                hello.token_table_ver = reader.read_uint()?;
            }
            2 => {
                mark_seen(&mut seen, 2)?;
                hello.context_id = reader.read_uint()?;
            }
            3 => {
                mark_seen(&mut seen, 3)?;
                hello.dict_hash = reader.read_bytes()?.to_vec();
            }
            4 => {
                mark_seen(&mut seen, 4)?;
                hello.max_datagram = reader.read_uint()?;
            }
            5 => {
                mark_seen(&mut seen, 5)?;
                hello.enc_suite = reader.read_uint()?;
            }
            6 => {
                mark_seen(&mut seen, 6)?;
                hello.cbor_mode = reader.read_uint()?;
            }
            7 => {
                mark_seen(&mut seen, 7)?;
                let kx_pub = reader.read_bytes()?;
                if kx_pub.len() != 32 {
                    return Err(TranslateError::InvalidCbor);
                }
                hello.kx_pub.copy_from_slice(kx_pub);
            }
            8 => {
                mark_seen(&mut seen, 8)?;
                hello.kx_mode = reader.read_uint()?;
            }
            9 => {
                mark_seen(&mut seen, 9)?;
                hello.kdf_mode = reader.read_uint()?;
            }
            10 => {
                mark_seen(&mut seen, 10)?;
                hello.aead_mode = reader.read_uint()?;
            }
            HELLO_KEY_ID_HINT_KEY => {
                if hello.key_id_hint.is_some() {
                    return Err(TranslateError::InvalidCbor);
                }
                hello.key_id_hint = Some(reader.read_bytes()?.to_vec());
            }
            _ => reader.skip_item()?,
        }
    }
    if seen.iter().any(|present| !present) || !reader.is_finished() {
        return Err(TranslateError::InvalidCbor);
    }
    validate_max_datagram(hello.max_datagram)?;
    Ok(hello)
}

pub fn encode_hello_ack(ack: &HelloAck) -> Result<Vec<u8>, TranslateError> {
    validate_max_datagram(ack.accept_max_datagram)?;
    let mut out = Vec::with_capacity(48);
    cbor_push_type_len(&mut out, 5, 3);
    cbor_push_uint(&mut out, HELLO_ACK_KX_PUB_KEY);
    cbor_push_bytes(&mut out, &ack.kx_pub);
    cbor_push_uint(&mut out, HELLO_ACK_ACCEPT_MAX_DATAGRAM_KEY);
    cbor_push_uint(&mut out, ack.accept_max_datagram);
    cbor_push_uint(&mut out, HELLO_ACK_ACCEPT_CRYPTO_KEY);
    cbor_push_uint(&mut out, ack.accept_crypto);
    Ok(out)
}

pub fn decode_hello_ack(bytes: &[u8]) -> Result<HelloAck, TranslateError> {
    let mut reader = CborReader::new(bytes);
    let field_count = reader.read_map_len()?;
    let mut seen_kx_pub = false;
    let mut seen_max_datagram = false;
    let mut seen_accept_crypto = false;
    let mut previous_key = None;
    let mut ack = HelloAck {
        kx_pub: [0; 32],
        accept_max_datagram: 0,
        accept_crypto: 0,
    };
    for _ in 0..field_count {
        let key = reader.read_uint()?;
        validate_map_key_order(&mut previous_key, key)?;
        match key {
            HELLO_ACK_KX_PUB_KEY => {
                if seen_kx_pub {
                    return Err(TranslateError::InvalidCbor);
                }
                seen_kx_pub = true;
                let kx_pub = reader.read_bytes()?;
                if kx_pub.len() != 32 {
                    return Err(TranslateError::InvalidCbor);
                }
                ack.kx_pub.copy_from_slice(kx_pub);
            }
            HELLO_ACK_ACCEPT_MAX_DATAGRAM_KEY => {
                if seen_max_datagram {
                    return Err(TranslateError::InvalidCbor);
                }
                seen_max_datagram = true;
                ack.accept_max_datagram = reader.read_uint()?;
            }
            HELLO_ACK_ACCEPT_CRYPTO_KEY => {
                if seen_accept_crypto {
                    return Err(TranslateError::InvalidCbor);
                }
                seen_accept_crypto = true;
                ack.accept_crypto = reader.read_uint()?;
            }
            _ => reader.skip_item()?,
        }
    }
    if !seen_kx_pub || !seen_max_datagram || !seen_accept_crypto || !reader.is_finished() {
        return Err(TranslateError::InvalidCbor);
    }
    validate_max_datagram(ack.accept_max_datagram)?;
    Ok(ack)
}

pub fn encode_dict_snapshot(snapshot: &DictSnapshot) -> Result<Vec<u8>, TranslateError> {
    validate_dict_snapshot_chunk(snapshot)?;
    let mut out = Vec::with_capacity(24 + snapshot.dict_chunk.len());
    cbor_push_type_len(&mut out, 5, 4);
    cbor_push_uint(&mut out, 0);
    cbor_push_uint(&mut out, snapshot.context_id);
    cbor_push_uint(&mut out, 1);
    cbor_push_uint(&mut out, snapshot.dict_seq);
    cbor_push_uint(&mut out, 2);
    cbor_push_uint(&mut out, snapshot.dict_total);
    cbor_push_uint(&mut out, 3);
    cbor_push_bytes(&mut out, &snapshot.dict_chunk);
    Ok(out)
}

pub fn decode_dict_snapshot(bytes: &[u8]) -> Result<DictSnapshot, TranslateError> {
    let mut reader = CborReader::new(bytes);
    let field_count = reader.read_map_len()?;
    let mut seen = [false; 4];
    let mut previous_key = None;
    let mut snapshot = DictSnapshot {
        context_id: 0,
        dict_seq: 0,
        dict_total: 0,
        dict_chunk: Vec::new(),
    };

    for _ in 0..field_count {
        let key = reader.read_uint()?;
        validate_map_key_order(&mut previous_key, key)?;
        match key {
            0 => {
                mark_seen(&mut seen, 0)?;
                snapshot.context_id = reader.read_uint()?;
            }
            1 => {
                mark_seen(&mut seen, 1)?;
                snapshot.dict_seq = reader.read_uint()?;
            }
            2 => {
                mark_seen(&mut seen, 2)?;
                snapshot.dict_total = reader.read_uint()?;
            }
            3 => {
                mark_seen(&mut seen, 3)?;
                snapshot.dict_chunk = reader.read_bytes()?.to_vec();
            }
            _ => reader.skip_item()?,
        }
    }
    if seen.iter().any(|present| !present) || !reader.is_finished() {
        return Err(TranslateError::InvalidCbor);
    }
    validate_dict_snapshot_chunk(&snapshot)?;
    Ok(snapshot)
}

/// Put a PIG-common THP-DICT-PACK into the existing DICT_SNAPSHOT outer
/// schema. The outer context/sequence fields and fragmentation contract are
/// unchanged.
pub fn encode_dict_snapshot_pack(
    context_id: u64,
    dict_seq: u64,
    dict_total: u64,
    input: &ThpDictPackRawInput<'_>,
) -> Result<DictSnapshot, TranslateError> {
    let dict_chunk = ThpDictPack::encode_raw(input).map_err(map_dict_pack_error)?;
    let snapshot = DictSnapshot {
        context_id,
        dict_seq,
        dict_total,
        dict_chunk,
    };
    validate_dict_snapshot_chunk(&snapshot)?;
    Ok(snapshot)
}

/// Decode a fully reassembled DICT_SNAPSHOT chunk as a PIG-common pack.
pub fn decode_dict_snapshot_pack(snapshot: &DictSnapshot) -> Result<ThpDictPack, TranslateError> {
    validate_dict_snapshot_chunk(snapshot)?;
    ThpDictPack::decode(&snapshot.dict_chunk).map_err(map_dict_pack_error)
}

/// Decode and bind a pack to the negotiated semantic identity before LIVE.
pub fn decode_dict_snapshot_pack_bound(
    snapshot: &DictSnapshot,
    semantic_dict_hash: &[u8; 32],
    protocol_spec_hash: &[u8; 32],
    dictionary_generation: u64,
) -> Result<ThpDictPack, TranslateError> {
    let pack = decode_dict_snapshot_pack(snapshot)?;
    pack.validate_binding(
        semantic_dict_hash,
        protocol_spec_hash,
        dictionary_generation,
    )
    .map_err(map_dict_pack_error)?;
    Ok(pack)
}

pub fn encode_dict_ack(ack: &DictAck) -> Result<Vec<u8>, TranslateError> {
    validate_dict_ack(ack)?;
    let mut out = Vec::with_capacity(24 + ack.dict_hash.len());
    cbor_push_type_len(&mut out, 5, 3);
    cbor_push_uint(&mut out, 0);
    cbor_push_uint(&mut out, ack.context_id);
    cbor_push_uint(&mut out, 1);
    cbor_push_bytes(&mut out, &ack.dict_hash);
    cbor_push_uint(&mut out, 2);
    cbor_push_uint(&mut out, ack.status);
    Ok(out)
}

pub fn decode_dict_ack(bytes: &[u8]) -> Result<DictAck, TranslateError> {
    let mut reader = CborReader::new(bytes);
    let field_count = reader.read_map_len()?;
    let mut seen = [false; 3];
    let mut previous_key = None;
    let mut ack = DictAck {
        context_id: 0,
        dict_hash: Vec::new(),
        status: 0,
    };

    for _ in 0..field_count {
        let key = reader.read_uint()?;
        validate_map_key_order(&mut previous_key, key)?;
        match key {
            0 => {
                mark_seen(&mut seen, 0)?;
                ack.context_id = reader.read_uint()?;
            }
            1 => {
                mark_seen(&mut seen, 1)?;
                ack.dict_hash = reader.read_bytes()?.to_vec();
            }
            2 => {
                mark_seen(&mut seen, 2)?;
                ack.status = reader.read_uint()?;
            }
            _ => reader.skip_item()?,
        }
    }
    if seen.iter().any(|present| !present) || !reader.is_finished() {
        return Err(TranslateError::InvalidCbor);
    }
    validate_dict_ack(&ack)?;
    Ok(ack)
}

/// Encode one complete, unencrypted bootstrap message as a Phase0 frame.
/// Fragmented dictionary snapshots must be reassembled before decoding with
/// [`decode_bootstrap_frame`].
pub fn encode_bootstrap_frame(message: &BootstrapMessage) -> Result<Vec<u8>, TranslateError> {
    let (token, payload) = match message {
        BootstrapMessage::Hello(hello) => (TOKEN_HELLO, encode_hello(hello)?),
        BootstrapMessage::HelloAck(ack) => (TOKEN_HELLO_ACK, encode_hello_ack(ack)?),
        BootstrapMessage::DictSnapshot(snapshot) => {
            (TOKEN_DICT_SNAPSHOT, encode_dict_snapshot(snapshot)?)
        }
        BootstrapMessage::DictAck(ack) => (TOKEN_DICT_ACK, encode_dict_ack(ack)?),
    };
    encode_phase0_frame(token, 0, &payload)
}

/// Decode one complete, unencrypted bootstrap Phase0 frame.
pub fn decode_bootstrap_frame(bytes: &[u8]) -> Result<BootstrapMessage, TranslateError> {
    let frame = decode_phase0_frame(bytes)?;
    if frame.flags != 0 {
        return Err(TranslateError::InvalidFlags);
    }
    decode_bootstrap_payload(frame.token, &frame.payload)
}

/// Decode a reassembled, unencrypted bootstrap message. This is the required
/// path for a fragmented `DICT_SNAPSHOT`.
pub fn decode_reassembled_bootstrap_message(
    message: &ReassembledMessage,
) -> Result<BootstrapMessage, TranslateError> {
    if message.flags & F_ENC != 0 {
        return Err(TranslateError::InvalidFlags);
    }
    decode_bootstrap_payload(message.token, &message.payload)
}

fn decode_bootstrap_payload(token: u8, payload: &[u8]) -> Result<BootstrapMessage, TranslateError> {
    match token {
        TOKEN_HELLO => Ok(BootstrapMessage::Hello(decode_hello(payload)?)),
        TOKEN_HELLO_ACK => Ok(BootstrapMessage::HelloAck(decode_hello_ack(payload)?)),
        TOKEN_DICT_SNAPSHOT => Ok(BootstrapMessage::DictSnapshot(decode_dict_snapshot(
            payload,
        )?)),
        TOKEN_DICT_ACK => Ok(BootstrapMessage::DictAck(decode_dict_ack(payload)?)),
        _ => Err(TranslateError::InvalidBootstrapToken),
    }
}

pub fn negotiate_max_datagram(local: u64, peer: u64) -> Result<u64, TranslateError> {
    validate_max_datagram(local)?;
    validate_max_datagram(peer)?;
    Ok(local.min(peer))
}

pub fn validate_dict_snapshot_chunk(snapshot: &DictSnapshot) -> Result<(), TranslateError> {
    if snapshot.dict_total == 0 || snapshot.dict_seq >= snapshot.dict_total {
        return Err(TranslateError::InvalidCbor);
    }
    Ok(())
}

pub fn validate_dict_snapshot_chunk_for_datagram(
    snapshot: &DictSnapshot,
    max_datagram: u64,
) -> Result<(), TranslateError> {
    validate_dict_snapshot_chunk(snapshot)?;
    validate_max_datagram(max_datagram)?;
    let encoded_len = encode_dict_snapshot(snapshot)?.len() as u64;
    if encoded_len > max_datagram.saturating_sub(FRAME_HEADER_LEN as u64) {
        return Err(TranslateError::InvalidLength);
    }
    Ok(())
}

fn map_dict_pack_error(_: ThpDictPackError) -> TranslateError {
    TranslateError::InvalidDictPack
}

fn validate_max_datagram(max_datagram: u64) -> Result<(), TranslateError> {
    if max_datagram == 0 {
        return Err(TranslateError::InvalidMaxDatagram);
    }
    Ok(())
}

fn validate_dict_ack(ack: &DictAck) -> Result<(), TranslateError> {
    if ack.status > 2 {
        return Err(TranslateError::InvalidCbor);
    }
    Ok(())
}

pub fn encode_header(header: &Header) -> Vec<u8> {
    let mut out = Vec::with_capacity(1 + 4 + 8 + 16 + 1 + 1 + 1);
    out.push(header.message_type);
    out.extend_from_slice(&header.payload_length.to_be_bytes());
    out.extend_from_slice(&header.timestamp_ns.to_be_bytes());
    out.extend_from_slice(&header.message_id);
    out.push(header.emotion_tag);
    out.push(header.emotion_score);
    out.push(header.intent);
    out
}

pub fn encode_phase0_frame(
    token: u8,
    flags: u8,
    payload: &[u8],
) -> Result<Vec<u8>, TranslateError> {
    validate_flags(flags)?;
    if payload.len() > u16::MAX as usize {
        return Err(TranslateError::InvalidLength);
    }
    let mut out = Vec::with_capacity(FRAME_HEADER_LEN + payload.len());
    out.push(token);
    out.push(flags);
    out.extend_from_slice(&(payload.len() as u16).to_be_bytes());
    out.extend_from_slice(payload);
    Ok(out)
}

pub fn decode_phase0_frame(bytes: &[u8]) -> Result<Phase0Frame, TranslateError> {
    if bytes.len() < FRAME_HEADER_LEN {
        return Err(TranslateError::InvalidLength);
    }
    let token = bytes[0];
    let flags = bytes[1];
    validate_flags(flags)?;
    let payload_len = u16::from_be_bytes([bytes[2], bytes[3]]) as usize;
    if bytes.len() != FRAME_HEADER_LEN + payload_len {
        return Err(TranslateError::FrameLengthMismatch);
    }
    let payload = bytes[FRAME_HEADER_LEN..].to_vec();
    if flags & F_CONT != 0 {
        decode_fragment_header(&payload)?;
    }
    Ok(Phase0Frame {
        token,
        flags,
        payload,
    })
}

pub fn fragment_phase0_message(
    token: u8,
    flags: u8,
    payload: &[u8],
    msg_id: [u8; 16],
    max_datagram: usize,
) -> Result<Vec<Vec<u8>>, TranslateError> {
    validate_flags(flags)?;
    if flags & (F_CONT | F_LAST) != 0 {
        return Err(TranslateError::InvalidFlags);
    }
    if max_datagram < FRAME_HEADER_LEN {
        return Err(TranslateError::FragmentTooSmall);
    }
    if payload.len() + FRAME_HEADER_LEN <= max_datagram {
        return Ok(vec![encode_phase0_frame(token, flags, payload)?]);
    }

    if max_datagram < FRAME_HEADER_LEN + FRAGMENT_HEADER_LEN + 1 {
        return Err(TranslateError::FragmentTooSmall);
    }
    let chunk_capacity = max_datagram - FRAME_HEADER_LEN - FRAGMENT_HEADER_LEN;
    let part_total = payload.len().div_ceil(chunk_capacity);
    if part_total == 0 || part_total > u8::MAX as usize {
        return Err(TranslateError::InvalidLength);
    }

    let mut frames = Vec::with_capacity(part_total);
    for (part_no, chunk) in payload.chunks(chunk_capacity).enumerate() {
        let header = FragmentHeader {
            msg_id,
            part_no: part_no as u8,
            part_total: part_total as u8,
            orig_token: token,
        };
        let mut fragment_payload = Vec::with_capacity(FRAGMENT_HEADER_LEN + chunk.len());
        fragment_payload.extend_from_slice(&header.msg_id);
        fragment_payload.push(header.part_no);
        fragment_payload.push(header.part_total);
        fragment_payload.push(header.orig_token);
        fragment_payload.extend_from_slice(chunk);

        let mut fragment_flags = flags | F_CONT;
        if part_no + 1 == part_total {
            fragment_flags |= F_LAST;
        }
        frames.push(encode_phase0_frame(
            TOKEN_UPDATE,
            fragment_flags,
            &fragment_payload,
        )?);
    }
    Ok(frames)
}

pub fn reassemble_phase0_fragments(
    frames: &[Phase0Frame],
) -> Result<ReassembledMessage, TranslateError> {
    let first = frames.first().ok_or(TranslateError::FragmentIncomplete)?;
    if first.token != TOKEN_UPDATE || first.flags & F_CONT == 0 {
        return Err(TranslateError::FragmentInvalid);
    }
    let first_header = decode_fragment_header(&first.payload)?;
    let part_total = first_header.part_total as usize;
    let mut parts: Vec<Option<&[u8]>> = vec![None; part_total];
    let mut final_count = 0u8;
    let flags = first.flags & F_ENC;

    for frame in frames {
        if frame.token != TOKEN_UPDATE || frame.flags & F_CONT == 0 || frame.flags & F_ENC != flags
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
        if parts[index].is_some() {
            return Err(TranslateError::FragmentDuplicate);
        }
        if frame.flags & F_LAST != 0 {
            final_count = final_count.saturating_add(1);
            if index + 1 != part_total {
                return Err(TranslateError::FragmentMismatch);
            }
        }
        parts[index] = Some(&frame.payload[FRAGMENT_HEADER_LEN..]);
    }

    if final_count != 1 || parts.iter().any(Option::is_none) {
        return Err(TranslateError::FragmentIncomplete);
    }

    let payload_len = parts
        .iter()
        .map(|part| part.expect("checked above").len())
        .sum();
    let mut payload = Vec::with_capacity(payload_len);
    for part in parts {
        payload.extend_from_slice(part.expect("checked above"));
    }
    Ok(ReassembledMessage {
        token: first_header.orig_token,
        flags,
        msg_id: first_header.msg_id,
        payload,
    })
}

fn validate_flags(flags: u8) -> Result<(), TranslateError> {
    if flags & !(F_CONT | F_LAST | F_ENC) != 0 || flags & F_LAST != 0 && flags & F_CONT == 0 {
        return Err(TranslateError::InvalidFlags);
    }
    Ok(())
}

fn decode_fragment_header(payload: &[u8]) -> Result<FragmentHeader, TranslateError> {
    if payload.len() < FRAGMENT_HEADER_LEN {
        return Err(TranslateError::FragmentInvalid);
    }
    let mut msg_id = [0u8; 16];
    msg_id.copy_from_slice(&payload[..16]);
    let part_no = payload[16];
    let part_total = payload[17];
    if part_total == 0 || part_no >= part_total {
        return Err(TranslateError::FragmentInvalid);
    }
    Ok(FragmentHeader {
        msg_id,
        part_no,
        part_total,
        orig_token: payload[18],
    })
}

pub fn encode_live_state_delta(delta: &LiveStateDelta) -> Result<Vec<u8>, TranslateError> {
    validate_live_state_delta(delta)?;

    let affect_present = delta.affect_tag.is_some();
    let field_count = 2
        + usize::from(delta.intent.is_some())
        + usize::from(delta.confidence.is_some())
        + usize::from(delta.urgency.is_some())
        + usize::from(delta.risk.is_some())
        + usize::from(affect_present)
        + usize::from(delta.contradiction_pressure.is_some())
        + usize::from(delta.novelty.is_some())
        + usize::from(delta.trust_delta.is_some())
        + usize::from(delta.repair_request.is_some());
    let mut out = Vec::with_capacity(32);
    cbor_push_type_len(&mut out, 5, field_count as u64);

    cbor_push_uint(&mut out, 0);
    cbor_push_bytes(&mut out, &delta.state_id);
    cbor_push_uint(&mut out, 1);
    cbor_push_uint(&mut out, delta.delta_seq as u64);
    push_optional_uint(&mut out, 2, delta.intent);
    push_optional_uint(&mut out, 3, delta.confidence);
    push_optional_uint(&mut out, 4, delta.urgency);
    push_optional_uint(&mut out, 5, delta.risk);
    if let (Some(tag), Some(score)) = (delta.affect_tag, delta.affect_score) {
        cbor_push_uint(&mut out, 6);
        cbor_push_bytes(&mut out, &[tag, score]);
    }
    push_optional_uint(&mut out, 7, delta.contradiction_pressure);
    push_optional_uint(&mut out, 8, delta.novelty);
    if let Some(value) = delta.trust_delta {
        cbor_push_uint(&mut out, 9);
        cbor_push_int(&mut out, value as i64);
    }
    push_optional_uint(&mut out, 10, delta.repair_request);
    Ok(out)
}

pub fn encode_live_state_delta_frame(delta: &LiveStateDelta) -> Result<Vec<u8>, TranslateError> {
    let payload = encode_live_state_delta(delta)?;
    encode_phase0_frame(TOKEN_LIVE_STATE_DELTA, 0, &payload)
}

pub fn decode_live_state_delta(bytes: &[u8]) -> Result<LiveStateDelta, TranslateError> {
    let mut reader = CborReader::new(bytes);
    let field_count = reader.read_map_len()?;
    let mut seen = [false; 11];
    let mut previous_key = None;
    let mut delta = LiveStateDelta {
        state_id: Vec::new(),
        delta_seq: 0,
        intent: None,
        confidence: None,
        urgency: None,
        risk: None,
        affect_tag: None,
        affect_score: None,
        contradiction_pressure: None,
        novelty: None,
        trust_delta: None,
        repair_request: None,
    };

    for _ in 0..field_count {
        let key = reader.read_uint()?;
        if previous_key.is_some_and(|previous| key <= previous) {
            return Err(TranslateError::InvalidCbor);
        }
        previous_key = Some(key);
        match key {
            0 => {
                mark_seen(&mut seen, 0)?;
                let bytes = reader.read_bytes()?;
                delta.state_id = bytes.to_vec();
            }
            1 => {
                mark_seen(&mut seen, 1)?;
                delta.delta_seq = reader.read_uint_as_u16()?;
            }
            2 => {
                mark_seen(&mut seen, 2)?;
                delta.intent = Some(reader.read_uint_as_u8()?);
            }
            3 => {
                mark_seen(&mut seen, 3)?;
                delta.confidence = Some(reader.read_uint_as_u8()?);
            }
            4 => {
                mark_seen(&mut seen, 4)?;
                delta.urgency = Some(reader.read_uint_as_u8()?);
            }
            5 => {
                mark_seen(&mut seen, 5)?;
                delta.risk = Some(reader.read_uint_as_u8()?);
            }
            6 => {
                mark_seen(&mut seen, 6)?;
                let affect = reader.read_bytes()?;
                if affect.len() != 2 {
                    return Err(TranslateError::InvalidCbor);
                }
                delta.affect_tag = Some(affect[0]);
                delta.affect_score = Some(affect[1]);
            }
            7 => {
                mark_seen(&mut seen, 7)?;
                delta.contradiction_pressure = Some(reader.read_uint_as_u8()?);
            }
            8 => {
                mark_seen(&mut seen, 8)?;
                delta.novelty = Some(reader.read_uint_as_u8()?);
            }
            9 => {
                mark_seen(&mut seen, 9)?;
                delta.trust_delta = Some(reader.read_int_as_i8()?);
            }
            10 => {
                mark_seen(&mut seen, 10)?;
                delta.repair_request = Some(reader.read_uint_as_u8()?);
            }
            _ => reader.skip_item()?,
        }
    }
    if !seen[0] || !seen[1] || !reader.is_finished() {
        return Err(TranslateError::InvalidCbor);
    }
    validate_live_state_delta(&delta)?;
    Ok(delta)
}

pub fn compare_payloads(
    text: &str,
    json: &str,
    delta: &LiveStateDelta,
) -> Result<PayloadComparison, TranslateError> {
    Ok(PayloadComparison {
        text_bytes: text.len(),
        json_bytes: json.len(),
        thp_tcp_bytes: encode_live_state_delta_frame(delta)?.len(),
    })
}

pub fn decode_header(bytes: &[u8]) -> Result<Header, TranslateError> {
    if bytes.len() < 32 {
        return Err(TranslateError::InvalidLength);
    }
    let message_type = bytes[0];
    let payload_length = u32::from_be_bytes([bytes[1], bytes[2], bytes[3], bytes[4]]);
    let timestamp_ns = u64::from_be_bytes([
        bytes[5], bytes[6], bytes[7], bytes[8], bytes[9], bytes[10], bytes[11], bytes[12],
    ]);
    let mut message_id = [0u8; 16];
    message_id.copy_from_slice(&bytes[13..29]);
    let emotion_tag = bytes[29];
    let emotion_score = bytes[30];
    let intent = bytes[31];
    Ok(Header {
        message_type,
        payload_length,
        timestamp_ns,
        message_id,
        emotion_tag,
        emotion_score,
        intent,
    })
}

pub fn english_to_frame(text: &str) -> Frame {
    let payload = text.as_bytes().to_vec();
    let header = Header {
        message_type: 0x20,
        payload_length: payload.len() as u32,
        timestamp_ns: 0,
        message_id: [0u8; 16],
        emotion_tag: 0,
        emotion_score: 0,
        intent: 0,
    };
    Frame { header, payload }
}

pub fn frame_to_english(frame: &Frame) -> Result<String, TranslateError> {
    String::from_utf8(frame.payload.clone()).map_err(|_| TranslateError::Utf8Error)
}

fn validate_live_state_delta(delta: &LiveStateDelta) -> Result<(), TranslateError> {
    if delta.affect_tag.is_some() != delta.affect_score.is_some() {
        return Err(TranslateError::InvalidCbor);
    }
    Ok(())
}

fn mark_seen(seen: &mut [bool], key: usize) -> Result<(), TranslateError> {
    if seen[key] {
        return Err(TranslateError::InvalidCbor);
    }
    seen[key] = true;
    Ok(())
}

fn validate_map_key_order(previous_key: &mut Option<u64>, key: u64) -> Result<(), TranslateError> {
    if previous_key.is_some_and(|previous| key <= previous) {
        return Err(TranslateError::InvalidCbor);
    }
    *previous_key = Some(key);
    Ok(())
}

fn push_optional_uint(out: &mut Vec<u8>, key: u64, value: Option<u8>) {
    if let Some(value) = value {
        cbor_push_uint(out, key);
        cbor_push_uint(out, value as u64);
    }
}

fn cbor_push_uint(out: &mut Vec<u8>, value: u64) {
    cbor_push_type_len(out, 0, value);
}

fn cbor_push_int(out: &mut Vec<u8>, value: i64) {
    if value >= 0 {
        cbor_push_uint(out, value as u64);
    } else {
        cbor_push_type_len(out, 1, (-1 - value) as u64);
    }
}

fn cbor_push_bytes(out: &mut Vec<u8>, value: &[u8]) {
    cbor_push_type_len(out, 2, value.len() as u64);
    out.extend_from_slice(value);
}

fn cbor_push_type_len(out: &mut Vec<u8>, major: u8, value: u64) {
    debug_assert!(major < 8);
    let head = major << 5;
    match value {
        0..=23 => out.push(head | value as u8),
        value if value <= u8::MAX as u64 => {
            out.push(head | 24);
            out.push(value as u8);
        }
        value if value <= u16::MAX as u64 => {
            out.push(head | 25);
            out.extend_from_slice(&(value as u16).to_be_bytes());
        }
        value if value <= u32::MAX as u64 => {
            out.push(head | 26);
            out.extend_from_slice(&(value as u32).to_be_bytes());
        }
        _ => {
            out.push(head | 27);
            out.extend_from_slice(&value.to_be_bytes());
        }
    }
}

struct CborReader<'a> {
    bytes: &'a [u8],
    position: usize,
}

impl<'a> CborReader<'a> {
    fn new(bytes: &'a [u8]) -> Self {
        Self { bytes, position: 0 }
    }

    fn is_finished(&self) -> bool {
        self.position == self.bytes.len()
    }

    fn read_initial(&mut self) -> Result<(u8, u8), TranslateError> {
        let initial = *self
            .bytes
            .get(self.position)
            .ok_or(TranslateError::InvalidCbor)?;
        self.position += 1;
        Ok((initial >> 5, initial & 0x1f))
    }

    fn read_argument(&mut self, additional: u8) -> Result<u64, TranslateError> {
        let (width, value) = match additional {
            0..=23 => (0, additional as u64),
            24 => (1, self.read_fixed::<1>()?[0] as u64),
            25 => (2, u16::from_be_bytes(self.read_fixed::<2>()?) as u64),
            26 => (4, u32::from_be_bytes(self.read_fixed::<4>()?) as u64),
            27 => (8, u64::from_be_bytes(self.read_fixed::<8>()?)),
            _ => return Err(TranslateError::InvalidCbor),
        };
        if width != 0 {
            let minimum = match width {
                1 => 24,
                2 => 256,
                4 => 65_536,
                8 => 4_294_967_296,
                _ => unreachable!(),
            };
            if value < minimum {
                return Err(TranslateError::InvalidCbor);
            }
        }
        Ok(value)
    }

    fn read_fixed<const N: usize>(&mut self) -> Result<[u8; N], TranslateError> {
        let end = self
            .position
            .checked_add(N)
            .ok_or(TranslateError::InvalidCbor)?;
        let bytes = self
            .bytes
            .get(self.position..end)
            .ok_or(TranslateError::InvalidCbor)?;
        self.position = end;
        let mut output = [0u8; N];
        output.copy_from_slice(bytes);
        Ok(output)
    }

    fn read_uint(&mut self) -> Result<u64, TranslateError> {
        let (major, additional) = self.read_initial()?;
        if major != 0 {
            return Err(TranslateError::InvalidCbor);
        }
        self.read_argument(additional)
    }

    fn read_uint_as_u8(&mut self) -> Result<u8, TranslateError> {
        self.read_uint()?
            .try_into()
            .map_err(|_| TranslateError::InvalidCbor)
    }

    fn read_uint_as_u16(&mut self) -> Result<u16, TranslateError> {
        self.read_uint()?
            .try_into()
            .map_err(|_| TranslateError::InvalidCbor)
    }

    fn read_int_as_i8(&mut self) -> Result<i8, TranslateError> {
        let (major, additional) = self.read_initial()?;
        let value = self.read_argument(additional)?;
        match major {
            0 => i8::try_from(value).map_err(|_| TranslateError::InvalidCbor),
            1 => {
                let value = i64::try_from(value).map_err(|_| TranslateError::InvalidCbor)?;
                i8::try_from(-1 - value).map_err(|_| TranslateError::InvalidCbor)
            }
            _ => Err(TranslateError::InvalidCbor),
        }
    }

    fn read_map_len(&mut self) -> Result<usize, TranslateError> {
        let (major, additional) = self.read_initial()?;
        if major != 5 {
            return Err(TranslateError::InvalidCbor);
        }
        self.read_argument(additional)?
            .try_into()
            .map_err(|_| TranslateError::InvalidCbor)
    }

    fn read_bytes(&mut self) -> Result<&'a [u8], TranslateError> {
        let (major, additional) = self.read_initial()?;
        if major != 2 {
            return Err(TranslateError::InvalidCbor);
        }
        let length: usize = self
            .read_argument(additional)?
            .try_into()
            .map_err(|_| TranslateError::InvalidCbor)?;
        let end = self
            .position
            .checked_add(length)
            .ok_or(TranslateError::InvalidCbor)?;
        let bytes = self
            .bytes
            .get(self.position..end)
            .ok_or(TranslateError::InvalidCbor)?;
        self.position = end;
        Ok(bytes)
    }

    fn skip_item(&mut self) -> Result<(), TranslateError> {
        let (major, additional) = self.read_initial()?;
        match major {
            0 | 1 => {
                self.read_argument(additional)?;
            }
            2 | 3 => {
                let length: usize = self
                    .read_argument(additional)?
                    .try_into()
                    .map_err(|_| TranslateError::InvalidCbor)?;
                let end = self
                    .position
                    .checked_add(length)
                    .ok_or(TranslateError::InvalidCbor)?;
                if self.bytes.get(self.position..end).is_none() {
                    return Err(TranslateError::InvalidCbor);
                }
                self.position = end;
            }
            4 => {
                let length = self.read_argument(additional)?;
                for _ in 0..length {
                    self.skip_item()?;
                }
            }
            5 => {
                let length = self.read_argument(additional)?;
                for _ in 0..length {
                    self.skip_item()?;
                    self.skip_item()?;
                }
            }
            6 => {
                self.read_argument(additional)?;
                self.skip_item()?;
            }
            7 => match additional {
                0..=23 => {}
                24 => {
                    self.read_fixed::<1>()?;
                }
                25 => {
                    self.read_fixed::<2>()?;
                }
                26 => {
                    self.read_fixed::<4>()?;
                }
                27 => {
                    self.read_fixed::<8>()?;
                }
                _ => return Err(TranslateError::InvalidCbor),
            },
            _ => return Err(TranslateError::InvalidCbor),
        }
        Ok(())
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn header_roundtrip() {
        let h = Header {
            message_type: 1,
            payload_length: 4,
            timestamp_ns: 42,
            message_id: [7u8; 16],
            emotion_tag: 2,
            emotion_score: 200,
            intent: 3,
        };
        let enc = encode_header(&h);
        let dec = decode_header(&enc).unwrap();
        assert_eq!(h, dec);
    }

    #[test]
    fn english_roundtrip() {
        let frame = english_to_frame("hi");
        let text = frame_to_english(&frame).unwrap();
        assert_eq!(text, "hi");
    }

    #[test]
    fn live_state_delta_is_compact() {
        let delta = LiveStateDelta {
            state_id: vec![0, 7],
            delta_seq: 42,
            intent: Some(3),
            confidence: Some(220),
            urgency: Some(180),
            risk: Some(90),
            affect_tag: Some(4),
            affect_score: Some(170),
            contradiction_pressure: Some(12),
            novelty: Some(40),
            trust_delta: Some(-3),
            repair_request: None,
        };
        let frame = encode_live_state_delta_frame(&delta).unwrap();
        assert_eq!(frame[0], TOKEN_LIVE_STATE_DELTA);
        assert_eq!(decode_live_state_delta(&frame[4..]).unwrap(), delta);
    }

    #[test]
    fn live_state_delta_is_canonical_cbor() {
        let delta = LiveStateDelta {
            state_id: vec![0, 7],
            delta_seq: 42,
            intent: None,
            confidence: None,
            urgency: None,
            risk: None,
            affect_tag: None,
            affect_score: None,
            contradiction_pressure: None,
            novelty: None,
            trust_delta: None,
            repair_request: None,
        };
        let payload = encode_live_state_delta(&delta).unwrap();
        assert_eq!(
            payload,
            vec![0xa2, 0x00, 0x42, 0x00, 0x07, 0x01, 0x18, 0x2a]
        );
        assert_eq!(decode_live_state_delta(&payload).unwrap(), delta);
        assert_eq!(
            decode_live_state_delta(&[0xa2, 0x18, 0x00, 0x42, 0x00, 0x07, 0x01, 0x18, 0x2a]),
            Err(TranslateError::InvalidCbor)
        );
    }

    #[test]
    fn phase0_frame_roundtrip_and_length_validation() {
        let bytes = encode_phase0_frame(0x08, F_ENC, b"read").unwrap();
        assert_eq!(bytes, vec![0x08, F_ENC, 0, 4, b'r', b'e', b'a', b'd']);
        assert_eq!(
            decode_phase0_frame(&bytes).unwrap(),
            Phase0Frame {
                token: 0x08,
                flags: F_ENC,
                payload: b"read".to_vec(),
            }
        );
        assert_eq!(
            decode_phase0_frame(&bytes[..bytes.len() - 1]),
            Err(TranslateError::FrameLengthMismatch)
        );
        assert_eq!(
            encode_phase0_frame(0x08, F_LAST, b"read"),
            Err(TranslateError::InvalidFlags)
        );
    }

    #[test]
    fn phase0_fragmentation_roundtrip_is_bounded() {
        let original = b"a deterministic message that crosses several datagrams";
        let msg_id = [0xabu8; 16];
        let frames = fragment_phase0_message(0x0b, F_ENC, original, msg_id, 32).unwrap();
        assert!(frames.len() > 1);
        let decoded = frames
            .iter()
            .map(|frame| decode_phase0_frame(frame).unwrap())
            .collect::<Vec<_>>();
        assert!(
            decoded
                .iter()
                .all(|frame| frame.payload.len() + FRAME_HEADER_LEN <= 32)
        );
        assert!(decoded.iter().all(|frame| frame.token == TOKEN_UPDATE));
        let rebuilt = reassemble_phase0_fragments(&decoded).unwrap();
        assert_eq!(rebuilt.token, 0x0b);
        assert_eq!(rebuilt.flags, F_ENC);
        assert_eq!(rebuilt.msg_id, msg_id);
        assert_eq!(rebuilt.payload, original);
    }

    #[test]
    fn phase0_fragmentation_rejects_missing_and_duplicate_parts() {
        let frames = fragment_phase0_message(
            0x0b,
            0,
            b"01234567890123456789012345678901234567890123456789",
            [1u8; 16],
            28,
        )
        .unwrap();
        let decoded = frames
            .iter()
            .map(|frame| decode_phase0_frame(frame).unwrap())
            .collect::<Vec<_>>();
        assert_eq!(
            reassemble_phase0_fragments(&decoded[..decoded.len() - 1]),
            Err(TranslateError::FragmentIncomplete)
        );
        let mut duplicate = decoded.clone();
        duplicate.push(decoded[0].clone());
        assert_eq!(
            reassemble_phase0_fragments(&duplicate),
            Err(TranslateError::FragmentDuplicate)
        );
    }

    #[test]
    fn bootstrap_payloads_roundtrip_with_deterministic_integer_maps() {
        let hello = Hello {
            proto_ver: 1,
            token_table_ver: 1,
            context_id: 7,
            dict_hash: vec![0xaa, 0xbb],
            max_datagram: DEFAULT_MAX_DATAGRAM,
            enc_suite: 1,
            cbor_mode: 1,
            kx_pub: [0x11; 32],
            kx_mode: 1,
            kdf_mode: 1,
            aead_mode: 1,
            key_id_hint: None,
        };
        let hello_bytes = encode_hello(&hello).unwrap();
        let mut expected_hello = vec![
            0xab, 0x00, 0x01, 0x01, 0x01, 0x02, 0x07, 0x03, 0x42, 0xaa, 0xbb, 0x04, 0x19, 0x04,
            0xb0, 0x05, 0x01, 0x06, 0x01, 0x07, 0x58, 0x20,
        ];
        expected_hello.extend([0x11; 32]);
        expected_hello.extend([0x08, 0x01, 0x09, 0x01, 0x0a, 0x01]);
        assert_eq!(hello_bytes, expected_hello);
        assert_eq!(decode_hello(&hello_bytes).unwrap(), hello);

        let hello_ack = HelloAck {
            kx_pub: [0x22; 32],
            accept_max_datagram: 1400,
            accept_crypto: 1,
        };
        let hello_ack_bytes = encode_hello_ack(&hello_ack).unwrap();
        let mut expected_hello_ack = vec![0xa3, 0x07, 0x58, 0x20];
        expected_hello_ack.extend([0x22; 32]);
        expected_hello_ack.extend([0x18, 0x40, 0x19, 0x05, 0x78, 0x18, 0x41, 0x01]);
        assert_eq!(hello_ack_bytes, expected_hello_ack);
        assert_eq!(decode_hello_ack(&hello_ack_bytes).unwrap(), hello_ack);

        let snapshot = DictSnapshot {
            context_id: 7,
            dict_seq: 0,
            dict_total: 1,
            dict_chunk: vec![0x10, 0x20],
        };
        let snapshot_bytes = encode_dict_snapshot(&snapshot).unwrap();
        assert_eq!(
            snapshot_bytes,
            vec![
                0xa4, 0x00, 0x07, 0x01, 0x00, 0x02, 0x01, 0x03, 0x42, 0x10, 0x20
            ]
        );
        assert_eq!(decode_dict_snapshot(&snapshot_bytes).unwrap(), snapshot);

        let ack = DictAck {
            context_id: 7,
            dict_hash: vec![0xaa, 0xbb],
            status: 0,
        };
        let ack_bytes = encode_dict_ack(&ack).unwrap();
        assert_eq!(
            ack_bytes,
            vec![0xa3, 0x00, 0x07, 0x01, 0x42, 0xaa, 0xbb, 0x02, 0x00]
        );
        assert_eq!(decode_dict_ack(&ack_bytes).unwrap(), ack);

        let hello_with_hint = Hello {
            key_id_hint: Some(vec![0x01, 0x02, 0x03]),
            ..hello.clone()
        };
        let hello_with_hint_bytes = encode_hello(&hello_with_hint).unwrap();
        assert_eq!(hello_with_hint_bytes[0], 0xac);
        assert_eq!(
            &hello_with_hint_bytes[hello_with_hint_bytes.len() - 6..],
            &[0x18, 0x40, 0x43, 0x01, 0x02, 0x03]
        );
        assert_eq!(
            decode_hello(&hello_with_hint_bytes).unwrap(),
            hello_with_hint
        );

        let bootstrap = BootstrapMessage::Hello(hello);
        let bootstrap_frame = encode_bootstrap_frame(&bootstrap).unwrap();
        assert_eq!(bootstrap_frame[0], TOKEN_HELLO);
        assert_eq!(decode_bootstrap_frame(&bootstrap_frame).unwrap(), bootstrap);

        let mut wrong_token = bootstrap_frame.clone();
        wrong_token[0] = TOKEN_UPDATE;
        assert_eq!(
            decode_bootstrap_frame(&wrong_token),
            Err(TranslateError::InvalidBootstrapToken)
        );

        let mut flagged = bootstrap_frame;
        flagged[1] = F_ENC;
        assert_eq!(
            decode_bootstrap_frame(&flagged),
            Err(TranslateError::InvalidFlags)
        );

        let large_snapshot = DictSnapshot {
            context_id: 7,
            dict_seq: 0,
            dict_total: 1,
            dict_chunk: vec![0x55; 40],
        };
        let snapshot_payload = encode_dict_snapshot(&large_snapshot).unwrap();
        let snapshot_fragments =
            fragment_phase0_message(TOKEN_DICT_SNAPSHOT, 0, &snapshot_payload, [0x44; 16], 32)
                .unwrap();
        let snapshot_frames = snapshot_fragments
            .iter()
            .map(|bytes| decode_phase0_frame(bytes).unwrap())
            .collect::<Vec<_>>();
        let reassembled = reassemble_phase0_fragments(&snapshot_frames).unwrap();
        assert_eq!(
            decode_reassembled_bootstrap_message(&reassembled).unwrap(),
            BootstrapMessage::DictSnapshot(large_snapshot)
        );
    }

    #[test]
    fn bootstrap_decoders_reject_missing_wrong_noncanonical_duplicate_and_trailing_data() {
        let hello = Hello {
            proto_ver: 1,
            token_table_ver: 1,
            context_id: 7,
            dict_hash: vec![0xaa],
            max_datagram: 1200,
            enc_suite: 1,
            cbor_mode: 1,
            kx_pub: [0x33; 32],
            kx_mode: 1,
            kdf_mode: 1,
            aead_mode: 1,
            key_id_hint: None,
        };
        let hello_bytes = encode_hello(&hello).unwrap();

        let mut trailing = hello_bytes.clone();
        trailing.push(0);
        assert_eq!(decode_hello(&trailing), Err(TranslateError::InvalidCbor));

        assert_eq!(
            decode_hello(&[0xa1, 0x00, 0x01]),
            Err(TranslateError::InvalidCbor)
        );
        assert_eq!(
            decode_hello(&[
                0xa7, 0x00, 0x01, 0x01, 0x01, 0x02, 0x07, 0x03, 0x41, 0xaa, 0x04, 0x18, 0x00, 0x05,
                0x01, 0x06, 0x01,
            ]),
            Err(TranslateError::InvalidCbor)
        );
        assert_eq!(
            decode_hello(&[
                0xa7, 0x00, 0x01, 0x01, 0x01, 0x02, 0x07, 0x03, 0x41, 0xaa, 0x05, 0x01, 0x04, 0x19,
                0x04, 0xb0, 0x06, 0x01,
            ]),
            Err(TranslateError::InvalidCbor)
        );
        assert_eq!(
            decode_hello(&[
                0xa8, 0x00, 0x01, 0x01, 0x01, 0x02, 0x07, 0x03, 0x41, 0xaa, 0x04, 0x19, 0x04, 0xb0,
                0x04, 0x01, 0x05, 0x01, 0x06, 0x01,
            ]),
            Err(TranslateError::InvalidCbor)
        );
        assert_eq!(
            decode_hello(&[
                0xa7, 0x00, 0x01, 0x01, 0x01, 0x02, 0x07, 0x03, 0x01, 0x04, 0x19, 0x04, 0xb0, 0x05,
                0x01, 0x06, 0x01,
            ]),
            Err(TranslateError::InvalidCbor)
        );

        assert_eq!(
            decode_hello_ack(&[0xa1, 0x18, 0x40, 0x01, 0x00]),
            Err(TranslateError::InvalidCbor)
        );
        assert_eq!(
            decode_dict_snapshot(&[0xa4, 0x00, 0x07, 0x01, 0x01, 0x02, 0x00, 0x03, 0x40]),
            Err(TranslateError::InvalidCbor)
        );
        assert_eq!(
            decode_dict_ack(&[0xa3, 0x00, 0x07, 0x01, 0x01, 0x02, 0x03]),
            Err(TranslateError::InvalidCbor)
        );
    }

    #[test]
    fn bootstrap_negotiates_minimum_datagram_and_validates_snapshot_boundaries() {
        assert_eq!(negotiate_max_datagram(1400, 1200).unwrap(), 1200);
        assert_eq!(negotiate_max_datagram(1200, 1400).unwrap(), 1200);
        assert_eq!(
            negotiate_max_datagram(0, 1200),
            Err(TranslateError::InvalidMaxDatagram)
        );

        let valid = DictSnapshot {
            context_id: 1,
            dict_seq: 1,
            dict_total: 2,
            dict_chunk: vec![0x01, 0x02],
        };
        assert!(validate_dict_snapshot_chunk(&valid).is_ok());
        assert!(validate_dict_snapshot_chunk_for_datagram(&valid, 64).is_ok());
        assert_eq!(
            validate_dict_snapshot_chunk_for_datagram(&valid, 8),
            Err(TranslateError::InvalidLength)
        );

        let out_of_range = DictSnapshot {
            dict_seq: 2,
            ..valid.clone()
        };
        assert_eq!(
            validate_dict_snapshot_chunk(&out_of_range),
            Err(TranslateError::InvalidCbor)
        );
        let zero_total = DictSnapshot {
            dict_total: 0,
            ..valid
        };
        assert_eq!(
            validate_dict_snapshot_chunk(&zero_total),
            Err(TranslateError::InvalidCbor)
        );
    }

    #[test]
    fn pig_dict_pack_uses_existing_snapshot_and_fragment_boundaries() {
        let semantic_hash = [0x11; 32];
        let protocol_hash = [0x22; 32];
        let input = ThpDictPackRawInput {
            semantic_dict_hash: semantic_hash,
            protocol_spec_hash: protocol_hash,
            dictionary_generation: 1,
            entry_count: 32,
            bit_order: pageindex2gpt_core::BitOrder::Msb0,
            valid_bit_len: 32,
            representation_generation: [0x33; 32],
            payload: b"id-delta-payload",
        };
        let snapshot = encode_dict_snapshot_pack(7, 0, 1, &input).unwrap();
        let snapshot_cbor = encode_dict_snapshot(&snapshot).unwrap();
        let decoded_snapshot = decode_dict_snapshot(&snapshot_cbor).unwrap();
        let pack =
            decode_dict_snapshot_pack_bound(&decoded_snapshot, &semantic_hash, &protocol_hash, 1)
                .unwrap();
        assert_eq!(pack.restore_payload().unwrap(), input.payload);

        let frames =
            fragment_phase0_message(TOKEN_DICT_SNAPSHOT, 0, &snapshot_cbor, [0x44; 16], 64)
                .unwrap();
        let decoded_frames = frames
            .iter()
            .map(|frame| decode_phase0_frame(frame).unwrap())
            .collect::<Vec<_>>();
        let rebuilt = reassemble_phase0_fragments(&decoded_frames).unwrap();
        assert_eq!(
            decode_reassembled_bootstrap_message(&rebuilt).unwrap(),
            BootstrapMessage::DictSnapshot(snapshot)
        );
    }

    #[test]
    fn pig_dict_pack_rejects_unknown_or_wrong_generation_before_live() {
        let snapshot = DictSnapshot {
            context_id: 7,
            dict_seq: 0,
            dict_total: 1,
            dict_chunk: b"not-a-pack".to_vec(),
        };
        assert_eq!(
            decode_dict_snapshot_pack(&snapshot),
            Err(TranslateError::InvalidDictPack)
        );

        let input = ThpDictPackRawInput {
            semantic_dict_hash: [0x11; 32],
            protocol_spec_hash: [0x22; 32],
            dictionary_generation: 2,
            entry_count: 1,
            bit_order: pageindex2gpt_core::BitOrder::Msb0,
            valid_bit_len: 8,
            representation_generation: [0x33; 32],
            payload: &[0x01],
        };
        let snapshot = encode_dict_snapshot_pack(7, 0, 1, &input).unwrap();
        assert_eq!(
            decode_dict_snapshot_pack_bound(&snapshot, &[0x11; 32], &[0x22; 32], 1),
            Err(TranslateError::InvalidDictPack)
        );
    }

    #[test]
    fn payload_comparison_shows_reduction() {
        let text = "I think this market move is moderately risky but the confidence is high and urgency is elevated.";
        let json = r#"{"state_id":7,"delta_seq":42,"intent":3,"confidence":220,"urgency":180,"risk":90,"affect_tag":4,"affect_score":170,"contradiction_pressure":12,"novelty":40,"trust_delta":-3}"#;
        let delta = LiveStateDelta {
            state_id: vec![0, 7],
            delta_seq: 42,
            intent: Some(3),
            confidence: Some(220),
            urgency: Some(180),
            risk: Some(90),
            affect_tag: Some(4),
            affect_score: Some(170),
            contradiction_pressure: Some(12),
            novelty: Some(40),
            trust_delta: Some(-3),
            repair_request: None,
        };
        let cmp = compare_payloads(text, json, &delta).unwrap();
        assert!(cmp.thp_tcp_bytes < cmp.text_bytes);
        assert!(cmp.thp_tcp_bytes < cmp.json_bytes);
    }
}
