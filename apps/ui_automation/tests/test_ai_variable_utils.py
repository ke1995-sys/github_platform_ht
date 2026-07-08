from django.test import SimpleTestCase

from apps.ui_automation.ai_variable_utils import (
    prepare_ai_task_description,
    process_inline_variable_saves,
)
from apps.ui_automation.runtime_variables import create_runtime_pool


class AIVariableUtilsTests(SimpleTestCase):
    def test_inline_save_bracket_syntax(self):
        pool = create_runtime_pool()
        task = '9:主题输入框填写: [保存为zt] 这是ai跟你交付的第一个邮件_abc-123'
        cleaned, saved = process_inline_variable_saves(task, pool)
        self.assertEqual(saved['zt'], '这是ai跟你交付的第一个邮件_abc-123')
        self.assertIn('这是ai跟你交付的第一个邮件_abc-123', cleaned)
        self.assertNotIn('[保存为zt]', cleaned)
        self.assertEqual(pool['zt'], '这是ai跟你交付的第一个邮件_abc-123')

    def test_brace_assign_syntax(self):
        pool = create_runtime_pool()
        task = '9:主题输入框填写: {zt}=这是ai跟你交付的第一个邮件_abc-123'
        cleaned, saved = process_inline_variable_saves(task, pool)
        self.assertEqual(saved['zt'], '这是ai跟你交付的第一个邮件_abc-123')
        self.assertIn('这是ai跟你交付的第一个邮件_abc-123', cleaned)
        self.assertNotIn('{zt}=', cleaned)

    def test_parse_declared_variable_names(self):
        from apps.ui_automation.ai_variable_utils import parse_declared_variable_names
        task = '9:[保存为zt] hello\n10:{phone}=13800138000'
        names = parse_declared_variable_names(task)
        self.assertEqual(names, ['phone', 'zt'])

    def test_inline_save_block_syntax(self):
        pool = create_runtime_pool()
        task = '主题: {{#zt}}邮件主题-001{{/zt}}'
        cleaned, saved = process_inline_variable_saves(task, pool)
        self.assertEqual(saved['zt'], '邮件主题-001')
        self.assertEqual(cleaned, '主题: 邮件主题-001')

    def test_prepare_skips_output_hint_for_inline_names(self):
        pool = create_runtime_pool()
        task = '9:主题填写: [保存为zt] hello-world'
        output_variables = [{'name': 'zt', 'source': 'inline_save', 'enabled': True}]
        cleaned, saved, hint = prepare_ai_task_description(task, pool, output_variables)
        self.assertEqual(saved['zt'], 'hello-world')
        self.assertEqual(hint, '')

    def test_prepare_keeps_output_hint_for_other_names(self):
        pool = create_runtime_pool()
        task = '9:主题填写: [保存为zt] hello-world'
        output_variables = [
            {'name': 'zt', 'source': 'output_marker', 'enabled': True},
            {'name': 'orderId', 'source': 'output_marker', 'enabled': True},
        ]
        _, saved, hint = prepare_ai_task_description(task, pool, output_variables)
        self.assertEqual(saved['zt'], 'hello-world')
        self.assertIn('orderId', hint)
        self.assertNotIn('zt', hint)
