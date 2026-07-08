"""Chromium 浏览器启动参数（Playwright / browser-use 共用）。"""

CHROMIUM_DISABLED_FEATURES = [
    'PasswordLeakDetection',
    'PrivacySandboxSettings4',
    'TranslateUI',
    'SavePasswordBubble',
    'AutofillServerCommunication',
    'PasswordManager',
    'PasswordImport',
    'CreditCardSave',
    'HeaderUI',
    'AccountConsistency',
]

CHROMIUM_COMMON_LAUNCH_ARGS = [
    '--disable-blink-features=AutomationControlled',
    '--ignore-certificate-errors',
    '--allow-insecure-localhost',
    '--disable-web-security',
]

CHROMIUM_PASSWORD_SUPPRESS_ARGS = [
    f'--disable-features={",".join(CHROMIUM_DISABLED_FEATURES)}',
    '--disable-infobars',
    '--disable-notifications',
    '--disable-save-password-bubble',
    '--disable-password-generation',
    '--disable-password-manager-reauthentication',
    '--disable-popup-blocking',
    '--no-default-browser-check',
    '--no-first-run',
    '--password-store=basic',
    '--use-mock-keychain',
    '--disable-device-discovery-notifications',
]


def get_chromium_launch_args(*, include_password_suppress: bool = True):
    args = list(CHROMIUM_COMMON_LAUNCH_ARGS)
    if include_password_suppress:
        args.extend(CHROMIUM_PASSWORD_SUPPRESS_ARGS)
    return args
