from django.test import SimpleTestCase

from apps.ui_automation.ai_base import (
    accept_enhanced_steps,
    filter_spurious_close_tab_steps,
    is_close_tab_step,
    task_mentions_close_tab,
)


class AITaskAnalysisTests(SimpleTestCase):
    def test_task_mentions_close_tab(self):
        self.assertTrue(task_mentions_close_tab('17. 关闭该标签页返回列表'))
        self.assertFalse(task_mentions_close_tab('1. 访问登录页\n2. 输入账号'))

    def test_is_close_tab_step(self):
        self.assertTrue(is_close_tab_step('关闭该标签页'))
        self.assertTrue(is_close_tab_step('关闭当前标签页'))
        self.assertFalse(is_close_tab_step('关闭弹窗提示'))
        self.assertFalse(is_close_tab_step('输入账号密码'))

    def test_filter_removes_spurious_close_tab(self):
        steps = ['关闭该标签页', '访问 https://example.com', '点击登录']
        task = '1. 访问 https://example.com\n2. 点击登录'
        result = filter_spurious_close_tab_steps(steps, task)
        self.assertEqual(result, ['访问 https://example.com', '点击登录'])

    def test_filter_keeps_close_tab_when_task_requires(self):
        steps = ['关闭该标签页', '返回列表']
        task = '1. 关闭该标签页\n2. 返回列表'
        result = filter_spurious_close_tab_steps(steps, task)
        self.assertEqual(result, steps)

    def test_accept_enhanced_steps_requires_same_count(self):
        original = ['访问 https://a.com', '输入账号']
        self.assertTrue(accept_enhanced_steps(original, ['打开 https://a.com 登录页', '在账号框输入账号']))
        self.assertFalse(accept_enhanced_steps(original, ['访问 https://a.com']))
        self.assertFalse(accept_enhanced_steps(original, ['访问 https://b.com', '输入账号']))

    def test_accept_enhanced_steps_preserves_variables(self):
        original = ['主题填写 ${random_uuid(4,1)}']
        self.assertTrue(accept_enhanced_steps(original, ['在主题框输入 ${random_uuid(4,1)}']))
        self.assertFalse(accept_enhanced_steps(original, ['在主题框输入随机主题']))
