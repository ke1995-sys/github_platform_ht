from django.test import SimpleTestCase

from apps.data_factory.tools.encryption_tools import EncryptionTools, CRYPTO_AVAILABLE

TEST_PUBLIC_KEY = """-----BEGIN PUBLIC KEY-----
MIIBIjANBgkqhkiG9w0BAQEFAAOCAQ8AMIIBCgKCAQEAi9mrFc9ojs804ETHu53gztQjgH2y3eBvKhi7wnz1r+Q35Jw4kwtEb1K1FhDT6fNbRA7Ma1Lif/yKYB3ml6ligR3hcNTqTnmU+V65H2t4D1wV545dBnR5RjEu8TDzBZVowVbfG1gn8vJF9j9eYgiaMU0kLeqW/ZkebXeyAJgeqfTeoYmyb7fGz2jhUlhsCTt/uOMzJDGGJ4X307Mr2P1jG/MKvjE/RkwS5c9GgGHICIpb3+bwSOxWmxiNiWx21QgRT+6QmC5fx+8PsYVMoqquJeplQmZXh/qIvSDKVd/A+GU85HglSMqJ0dh+O8tJUGXBjZDS0LJPnKY8FtS5Cp6X3wIDAQAB
-----END PUBLIC KEY-----"""


class RsaEncryptToolTests(SimpleTestCase):
    def setUp(self):
        if not CRYPTO_AVAILABLE:
            self.skipTest('pycryptodome not installed')

    def test_rsa_encrypt_returns_base64_ciphertext(self):
        result = EncryptionTools.rsa_encrypt('secret123', TEST_PUBLIC_KEY, 'PKCS1')
        self.assertNotIn('error', result)
        self.assertGreaterEqual(result['length'], 300)
        self.assertFalse(result['result'].startswith('U2FsdGVkX1'))

    def test_rsa_encrypt_rejects_invalid_padding(self):
        result = EncryptionTools.rsa_encrypt('secret123', TEST_PUBLIC_KEY, 'UNKNOWN')
        self.assertIn('error', result)

    def test_variable_resolver_rsa_encrypt_and_cache(self):
        from apps.core.variable_resolver import VariableResolver

        resolver = VariableResolver()
        inline_key = TEST_PUBLIC_KEY.replace('\n', '\\n')
        expression = f'${{rsa_encrypt(testpass, {inline_key})}}'
        first = resolver.resolve(expression)
        second = resolver.resolve(expression)
        self.assertGreaterEqual(len(first), 300)
        self.assertEqual(first, second)
