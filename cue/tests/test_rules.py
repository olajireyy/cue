import unittest

from cue.extractor import should_scan, extract_meetings
from cue.extractor.preferences import UserPreferences


class KeywordRulesTests(unittest.TestCase):
    def test_custom_list_replaces_hidden_defaults(self):
        prefs = UserPreferences(['defense'], [])
        self.assertTrue(should_scan('Defense tomorrow at 3pm', prefs))
        self.assertFalse(should_scan('Meeting tomorrow at 3pm', prefs))

    def test_empty_list_disables_matching(self):
        self.assertFalse(should_scan('Meeting tomorrow at 3pm', UserPreferences([], [])))

    def test_ignore_wins_over_trigger(self):
        self.assertEqual(extract_meetings('Forwarded defense tomorrow at 3pm',
                                         UserPreferences(['defense'], ['forwarded'])), [])
