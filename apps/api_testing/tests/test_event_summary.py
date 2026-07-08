from django.test import SimpleTestCase

from apps.api_testing.event_summary import infer_event_summary_rule


class EventSummaryRuleTests(SimpleTestCase):
    def test_login_post(self):
        summary, source = infer_event_summary_rule('POST', 'https://api.example.com/auth/login', {'type': 'json', 'data': {'user': 'a'}})
        self.assertEqual(source, 'rule')
        self.assertIn('登录', summary)

    def test_init_menu(self):
        summary, _ = infer_event_summary_rule('GET', 'https://api.example.com/system/menu/tree')
        self.assertIn('初始化', summary)

    def test_send_mail(self):
        summary, _ = infer_event_summary_rule(
            'POST',
            'https://api.example.com/mx/mail/save',
            {'type': 'json', 'data': {'subject': 'hello'}},
        )
        self.assertIn('邮件', summary)
