#!/usr/bin/env python

"""Fix Element Plus dynamic el-id-* locators to stable placeholder/text/xpath."""

import os

import re

import sys



import django



ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

sys.path.insert(0, ROOT)

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'backend.settings')

django.setup()



from apps.ui_automation.models import Element, LocatorStrategy  # noqa: E402

from apps.ui_automation.locator_utils import is_fallback_text_name, is_unstable_el_id_locator  # noqa: E402



# element name (substring) -> (strategy_name, locator_value)

NAME_FIXES = {

    '请输入用户名': ('placeholder', '请输入用户名'),

    '用户名': ('placeholder', '请输入用户名'),

    '请输入密码': ('placeholder', '请输入密码'),

    '密码': ('placeholder', '请输入密码'),

    '请输入验证码': ('placeholder', '请输入验证码'),

    '验证码': ('placeholder', '请输入验证码'),

}





def get_strategy(name: str) -> LocatorStrategy:

    strategy = LocatorStrategy.objects.filter(name__iexact=name).first()

    if not strategy:

        raise RuntimeError(f'定位策略不存在: {name}')

    return strategy





def resolve_fix(element: Element):

    value = (element.locator_value or '').strip()

    if not is_unstable_el_id_locator(value):

        return None



    for key, fix in NAME_FIXES.items():

        if key in (element.name or ''):

            return fix



    name = (element.name or '').strip()

    if is_fallback_text_name(name):

        return 'text', name



    return None





def main():

    placeholder_strategy = get_strategy('placeholder')

    text_strategy = get_strategy('text')

    xpath_strategy = get_strategy('xpath')



    updated = 0

    skipped = 0



    qs = Element.objects.all()

    candidates = [el for el in qs if is_unstable_el_id_locator(el.locator_value or '')]

    print(f'找到 {len(candidates)} 个使用 el-id-* 的元素')



    for element in candidates:

        fix = resolve_fix(element)

        if not fix:

            print(f'  跳过（无法推断）: id={element.id} name={element.name!r} value={element.locator_value!r}')

            skipped += 1

            continue



        strategy_name, value = fix

        if strategy_name == 'placeholder':

            element.locator_strategy = placeholder_strategy

        elif strategy_name == 'text':

            element.locator_strategy = text_strategy

        else:

            element.locator_strategy = xpath_strategy

        element.locator_value = value



        element.save(update_fields=['locator_strategy', 'locator_value', 'updated_at'])

        print(f'  已修复: id={element.id} name={element.name!r} -> {strategy_name}={value!r}')

        updated += 1



    print(f'\n完成: 修复 {updated} 个, 跳过 {skipped} 个')





if __name__ == '__main__':

    main()

