"""Five synthetic replies from one document tagger. Run with llmserde==0.1.0."""

import json
import unittest

import llmserde


def decode_tags(value):
    if not isinstance(value, dict) or not isinstance(value.get("tags"), list):
        raise ValueError("Expected an object with a tags array")
    if not all(isinstance(item, str) for item in value["tags"]):
        raise ValueError("Expected string tags")
    return value["tags"]


def read_reply(text):
    return llmserde.parse_with_report(text, decoder=decode_tags, capture_error_input=False)


class TaggerTests(unittest.TestCase):
    def test_same_tags_different_evidence(self):
        original = read_reply('Suggested tags:\n{"tags":["rust","json"]}')
        normalized = read_reply('Suggested tags:\n{"tags":["rust","json"],}')
        for result in (original, normalized):
            self.assertEqual(result["status"], "accepted")
            self.assertEqual(result["value"], ["rust", "json"])
            self.assertEqual(result["report"]["checks"]["application_type"], "passed")
            self.assertEqual(result["report"]["checks"]["schema"], "not_run")
        self.assertEqual(original["report"]["checks"]["original_syntax"], "passed")
        self.assertEqual(normalized["report"]["checks"]["original_syntax"], "failed")

    def test_two_values_for_one_key(self):
        raw = '{"tags":["rust"],"tags":["json"]}'
        self.assertEqual(json.loads(raw), {"tags": ["json"]})  # Python's default keeps the last.
        result = read_reply(raw)
        self.assertEqual(result["error"]["code"], "duplicate_key")
        self.assertEqual(result["report"]["checks"]["application_type"], "not_run")

    def test_two_distinct_candidates(self):
        result = read_reply('{"tags":["rust"]} {"tags":["json"]}')
        self.assertEqual(result["error"]["code"], "ambiguous_candidates")
        self.assertEqual(result["report"]["checks"]["application_type"], "not_run")

    def test_valid_json_wrong_type(self):
        result = read_reply('{"tags":"rust"}')
        self.assertEqual(result["error"]["code"], "application_type_rejected")
        self.assertEqual(result["report"]["checks"]["application_type"], "failed")


if __name__ == "__main__":
    unittest.main(verbosity=2)
