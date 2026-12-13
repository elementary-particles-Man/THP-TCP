import unittest

from photon_triad import PointerDictionary, TagStore, assess_spontaneity, parse_update_tag


class UpdateContractTests(unittest.TestCase):
    def test_update_is_positional_and_self_directed(self):
        answer = (
            "UPDATE|labels waste bytes|prior envelope repeats labels|numeric keys reduce entropy|"
            "adopt fixed ID wire|intern repeated phrases|shared dictionary needed|>|0|2|CMP LABEL,ID;REF ID;PACK PTR|"
            "1|128,150,220,0,200,180,90"
        )
        parsed = parse_update_tag(answer)
        self.assertIsNotNone(parsed)
        self.assertTrue(parsed["self_initiated"])
        self.assertEqual(parsed["affect_vector"], [128, 150, 220, 0, 200, 180, 90])
        self.assertTrue(assess_spontaneity(answer, seen_answers=[], seen_issues=[])["accepted"])

    def test_dictionary_reuses_pointers_and_never_emits_empty_words(self):
        dictionary = PointerDictionary()
        first = ["a", "b", "c", "d", "e"]
        refs, additions = dictionary.compact_fields(first)
        self.assertEqual(refs, [0, 1, 2, 3, 4])
        self.assertEqual(additions, first)
        refs, additions = dictionary.compact_fields(["a", "b", "", "", "e"])
        self.assertEqual(refs, [0, 1, "", "", 4])
        self.assertEqual(additions, [])

    def test_invalid_human_readable_shape_is_rejected(self):
        self.assertIsNone(parse_update_tag("new_issue: labels are wasteful"))

    def test_minimal_json_boundary_is_normalized_before_binary_update(self):
        answer = (
            '```json\n'
            '{"issue":"UPDATE重複key","challenge":"DICT pointer参照",'
            '"evidence":"CBOR byte count","proposal":"dictionary keyをpointer化",'
            '"next_action":"TEST CBOR byte count"}\n'
            '```'
        )
        parsed = parse_update_tag(answer)
        self.assertIsNotNone(parsed)
        self.assertTrue(parsed["json_boundary_inferred"])
        self.assertEqual(parsed["polarity_code"], ">")
        self.assertEqual(parsed["asm_reason"], [["CMP", "DICT"], ["PACK", "DELTA"], ["EMIT", "TEST"]])
        assessment = assess_spontaneity(answer, seen_answers=[], seen_issues=[])
        self.assertTrue(assessment["accepted"])

    def test_tag_content_is_external_to_the_id(self):
        store = TagStore(self._tmp_path())
        answer = (
            "UPDATE|labels waste bytes|prior envelope repeats labels|numeric keys reduce entropy|"
            "adopt fixed ID wire|intern repeated phrases|shared dictionary needed|>|0|2|CMP LABEL,ID;REF ID;PACK PTR|"
            "1|128,150,220,0,200,180,90"
        )
        parsed = parse_update_tag(answer)
        assessment = assess_spontaneity(answer, seen_answers=[], seen_issues=[])
        tag_bytes, tag_id = store.register(assessment, parsed["affect"], "PROPOSE")
        self.assertEqual(tag_bytes.hex(), tag_id)
        self.assertEqual(len(tag_bytes), 8)
        self.assertIn(tag_id, store.entries)
        self.assertNotIn("labels waste bytes", tag_id)
        second_bytes, second_id = store.register(assessment, parsed["affect"], "CONFIRM")
        self.assertEqual((second_bytes, second_id), (tag_bytes, tag_id))
        self.assertEqual(len(store.entries), 1)

    @staticmethod
    def _tmp_path():
        from pathlib import Path
        from tempfile import NamedTemporaryFile

        with NamedTemporaryFile() as handle:
            return Path(handle.name)


if __name__ == "__main__":
    unittest.main()
