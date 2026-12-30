import unittest
from unittest.mock import Mock
from baseline import assess,BASE,completion


class Test(unittest.TestCase):
    def test_independent(self):
        r=completion([dict(role='user',content='test')],BASE)
        self.assertEqual(r['prompt'],'user:\n  test\nassistant:\n  ')
        self.assertEqual(r['max_tokens'],2048)
        self.assertNotIn('-it',BASE)

    def test_no_execution(self):
        checker=Mock()
        for typ in ('rubric','code_tests'):
            self.assertIsNone(assess(dict(check_type=typ,machine_checkable=True),'x','stop',checker))
        checker.assert_not_called()

    def test_truncation(self):
        q=dict(check_type='exact',machine_checkable=True)
        checker=Mock(return_value=dict(passed=True))
        self.assertFalse(assess(q,'x','length',checker))
        self.assertFalse(assess(q,' ','stop',checker))
        checker.assert_not_called()
        self.assertTrue(assess(q,'x','stop',checker))
