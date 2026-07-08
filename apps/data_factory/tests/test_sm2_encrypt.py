from django.test import SimpleTestCase

from apps.data_factory.tools.encryption_tools import EncryptionTools, GMSSL_AVAILABLE

SABER_PUBLIC_KEY = (
    '045f4fcbd48a06871219c2266ab838193d2fb540a0c1a9f5bbe51dcf0a070dbdd7991d6eef40d89f'
    '7782e28cd75fca56e227e5881a8b61e641fd8fde863cc451ea'
)


class Sm2EncryptToolTests(SimpleTestCase):
    def setUp(self):
        if not GMSSL_AVAILABLE:
            self.skipTest('gmssl not installed')

    def test_sm2_encrypt_returns_hex_ciphertext(self):
        result = EncryptionTools.sm2_encrypt('test123', SABER_PUBLIC_KEY, 0)
        self.assertNotIn('error', result)
        self.assertEqual(result['algorithm'], 'SM2-C1C2C3')
        self.assertGreaterEqual(result['length'], 180)
        self.assertTrue(all(c in '0123456789abcdef' for c in result['result']))

    def test_sm2_encrypt_rejects_invalid_mode(self):
        result = EncryptionTools.sm2_encrypt('test123', SABER_PUBLIC_KEY, 9)
        self.assertIn('error', result)

    def test_variable_resolver_sm2_encrypt_and_cache(self):
        from apps.core.variable_resolver import VariableResolver

        resolver = VariableResolver()
        expression = f'${{sm2_encrypt(testpass, {SABER_PUBLIC_KEY}, 0)}}'
        first = resolver.resolve(expression)
        second = resolver.resolve(expression)
        self.assertEqual(first, second)
        self.assertGreater(len(first), 100)

    def test_sm2_encrypt_numeric_password(self):
        result = EncryptionTools.sm2_encrypt(123456, SABER_PUBLIC_KEY, 0)
        self.assertNotIn('error', result)
        self.assertGreaterEqual(result['length'], 180)
