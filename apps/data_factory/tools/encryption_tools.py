# -*- coding: utf-8 -*-
# -----------------------------
# @Author    : 影子
# @Time      : 2026/1/15 23:01
# @Software  : PyCharm
# @FileName  : encryption_tools.py
# -----------------------------
"""
加密工具
"""
import hashlib
import base64
import logging
from typing import Dict, Any

try:
    from Crypto.Cipher import AES, PKCS1_OAEP, PKCS1_v1_5
    from Crypto.Protocol.KDF import PBKDF2
    from Crypto.PublicKey import RSA
    from Crypto.Util.Padding import pad, unpad
    from Crypto.Random import get_random_bytes

    CRYPTO_AVAILABLE = True
except ImportError:
    CRYPTO_AVAILABLE = False

try:
    from gmssl import sm2 as gmssl_sm2

    GMSSL_AVAILABLE = True
except ImportError:
    GMSSL_AVAILABLE = False

logger = logging.getLogger(__name__)


class EncryptionTools:
    """加密工具类"""

    @staticmethod
    def md5_hash(text: str) -> Dict[str, Any]:
        """MD5加密"""
        try:
            md5_hash = hashlib.md5(text.encode('utf-8')).hexdigest()
            return {
                'result': md5_hash,
                'algorithm': 'MD5',
                'input_length': len(text),
                'hash_length': len(md5_hash)
            }
        except Exception as e:
            return {'error': f'MD5加密失败: {str(e)}'}

    @staticmethod
    def sha1_hash(text: str) -> Dict[str, Any]:
        """SHA1加密"""
        try:
            sha1_hash = hashlib.sha1(text.encode('utf-8')).hexdigest()
            return {
                'result': sha1_hash,
                'algorithm': 'SHA-1',
                'input_length': len(text),
                'hash_length': len(sha1_hash)
            }
        except Exception as e:
            return {'error': f'SHA1加密失败: {str(e)}'}

    @staticmethod
    def sha256_hash(text: str) -> Dict[str, Any]:
        """SHA256加密"""
        try:
            sha256_hash = hashlib.sha256(text.encode('utf-8')).hexdigest()
            return {
                'result': sha256_hash,
                'algorithm': 'SHA-256',
                'input_length': len(text),
                'hash_length': len(sha256_hash)
            }
        except Exception as e:
            return {'error': f'SHA256加密失败: {str(e)}'}

    @staticmethod
    def sha512_hash(text: str) -> Dict[str, Any]:
        """SHA512加密"""
        try:
            sha512_hash = hashlib.sha512(text.encode('utf-8')).hexdigest()
            return {
                'result': sha512_hash,
                'algorithm': 'SHA-512',
                'input_length': len(text),
                'hash_length': len(sha512_hash)
            }
        except Exception as e:
            return {'error': f'SHA512加密失败: {str(e)}'}

    @staticmethod
    def hash_comparison(text: str, hash_value: str, algorithm: str = 'md5') -> Dict[str, Any]:
        """哈希值比对"""
        try:
            hash_functions = {
                'md5': hashlib.md5,
                'sha1': hashlib.sha1,
                'sha256': hashlib.sha256,
                'sha512': hashlib.sha512
            }

            if algorithm not in hash_functions:
                return {'error': f'不支持的哈希算法: {algorithm}'}

            computed_hash = hash_functions[algorithm](text.encode('utf-8')).hexdigest()
            is_match = computed_hash.lower() == hash_value.lower()

            return {
                'result': is_match,
                # 'is_match': is_match,
                'computed_hash': computed_hash,
                'provided_hash': hash_value,
                'algorithm': algorithm
            }
        except Exception as e:
            return {'error': f'哈希比对失败: {str(e)}'}

    @staticmethod
    def base64_encode(text: str, encoding: str = 'utf-8') -> Dict[str, Any]:
        """Base64编码"""
        try:
            encoded = base64.b64encode(text.encode(encoding)).decode(encoding)
            return {
                'result': encoded,
                'input_length': len(text),
                'encoded_length': len(encoded),
                'encoding': encoding
            }
        except Exception as e:
            return {'error': f'Base64编码失败: {str(e)}'}

    @staticmethod
    def base64_decode(text: str, encoding: str = 'utf-8') -> Dict[str, Any]:
        """Base64解码"""
        try:
            decoded = base64.b64decode(text.encode(encoding)).decode(encoding)
            return {
                'result': decoded,
                'encoded_length': len(text),
                'decoded_length': len(decoded),
                'encoding': encoding
            }
        except Exception as e:
            return {'error': f'Base64解码失败: {str(e)}'}

    @staticmethod
    def aes_encrypt(text: str, password: str, mode: str = 'CBC') -> Dict[str, Any]:
        """AES加密"""
        if not CRYPTO_AVAILABLE:
            return {'error': 'pycryptodome模块未安装，请先安装！'}

        try:
            # 使用PBKDF2从密码生成密钥
            salt = get_random_bytes(16)
            key = PBKDF2(password, salt, dkLen=32, count=100000)

            # 初始化向量
            iv = get_random_bytes(16)

            # 加密
            if mode == 'CBC':
                cipher = AES.new(key, AES.MODE_CBC, iv)
                ct_bytes = cipher.encrypt(pad(text.encode('utf-8'), AES.block_size))
            elif mode == 'ECB':
                cipher = AES.new(key, AES.MODE_ECB)
                ct_bytes = cipher.encrypt(pad(text.encode('utf-8'), AES.block_size))
                iv = b''  # ECB不需要IV
            else:
                return {'error': f'不支持的AES模式: {mode}'}

            # 组合salt、iv和密文
            encrypted_data = salt + iv + ct_bytes

            # 转换为Base64字符串
            encrypted_str = base64.b64encode(encrypted_data).decode('utf-8')

            return {
                'result': encrypted_str,
                'algorithm': f'AES-{mode}',
                'key_length': 256
            }
        except Exception as e:
            return {'error': f'AES加密失败: {str(e)}'}

    @staticmethod
    def _normalize_pem_public_key(public_key: str) -> str:
        pem = (public_key or '').strip()
        pem = pem.replace('\\n', '\n')
        return pem

    @staticmethod
    def rsa_encrypt(text: str, public_key: str, padding: str = 'PKCS1') -> Dict[str, Any]:
        """RSA 公钥加密（默认 PKCS1，兼容 JSEncrypt / 常见登录 pass 字段）"""
        if not CRYPTO_AVAILABLE:
            return {'error': 'pycryptodome模块未安装，请先安装！'}

        try:
            pem = EncryptionTools._normalize_pem_public_key(public_key)
            if not pem:
                return {'error': 'RSA 公钥不能为空'}

            key = RSA.import_key(pem)
            padding_norm = (padding or 'PKCS1').upper().replace('-', '_').replace(' ', '')
            if padding_norm in ('PKCS1', 'PKCS1_V1_5', 'PKCS1V15'):
                cipher = PKCS1_v1_5.new(key)
                algorithm = 'RSA-PKCS1-v1_5'
            elif padding_norm in ('OAEP', 'PKCS1_OAEP'):
                cipher = PKCS1_OAEP.new(key)
                algorithm = 'RSA-OAEP'
            else:
                return {'error': f'不支持的 RSA padding: {padding}，请使用 PKCS1 或 OAEP'}

            encrypted = cipher.encrypt(str(text if text is not None else '').encode('utf-8'))
            if not encrypted:
                return {'error': 'RSA 加密失败'}

            encrypted_b64 = base64.b64encode(encrypted).decode('ascii')
            return {
                'result': encrypted_b64,
                'algorithm': algorithm,
                'length': len(encrypted_b64),
            }
        except Exception as e:
            logger.error('RSA加密失败: %s', e)
            return {'error': f'RSA加密失败: {str(e)}'}

    @staticmethod
    def _normalize_sm2_public_key(public_key: str) -> str:
        key = (public_key or '').strip().replace('\\n', '')
        if not key:
            return ''
        if not key.startswith('04'):
            key = '04' + key
        return key

    @staticmethod
    def sm2_encrypt(text: str, public_key: str, cipher_mode: int = 0) -> Dict[str, Any]:
        """SM2 公钥加密（默认 C1C2C3 / cipherMode=0，兼容 Saber3 与 sm-crypto）"""
        if not GMSSL_AVAILABLE:
            return {'error': 'gmssl模块未安装，请先安装！'}

        try:
            pub = EncryptionTools._normalize_sm2_public_key(public_key)
            if not pub:
                return {'error': 'SM2 公钥不能为空'}

            mode = int(cipher_mode if cipher_mode is not None else 0)
            if mode not in (0, 1):
                return {'error': 'SM2 cipherMode 仅支持 0(C1C2C3) 或 1(C1C3C2)'}

            crypt = gmssl_sm2.CryptSM2(public_key=pub, private_key='', mode=mode)
            encrypted = crypt.encrypt(str(text if text is not None else '').encode('utf-8'))
            if not encrypted:
                return {'error': 'SM2 加密失败'}

            encrypted_hex = encrypted.hex()
            return {
                'result': encrypted_hex,
                'algorithm': 'SM2-C1C2C3' if mode == 0 else 'SM2-C1C3C2',
                'length': len(encrypted_hex),
            }
        except Exception as e:
            logger.error('SM2加密失败: %s', e)
            return {'error': f'SM2加密失败: {str(e)}'}

    @staticmethod
    def aes_decrypt(encrypted_text: str, password: str, mode: str = 'CBC') -> Dict[str, Any]:
        """AES解密"""
        if not CRYPTO_AVAILABLE:
            return {'error': 'pycryptodome模块未安装，请先安装！'}

        try:
            # 解码Base64
            encrypted_data = base64.b64decode(encrypted_text.encode('utf-8'))

            # 提取salt和iv
            salt = encrypted_data[:16]

            if mode == 'ECB':
                iv = b''
                ct_bytes = encrypted_data[16:]
            else:  # CBC
                iv = encrypted_data[16:32]
                ct_bytes = encrypted_data[32:]

            # 使用PBKDF2从密码生成密钥
            key = PBKDF2(password, salt, dkLen=32, count=100000)

            # 解密
            if mode == 'CBC':
                cipher = AES.new(key, AES.MODE_CBC, iv)
            elif mode == 'ECB':
                cipher = AES.new(key, AES.MODE_ECB)
            else:
                return {'error': f'不支持的AES模式: {mode}'}

            pt_bytes = unpad(cipher.decrypt(ct_bytes), AES.block_size)
            decrypted_text = pt_bytes.decode('utf-8')

            return {
                'result': decrypted_text,
                'algorithm': f'AES-{mode}',
                'success': True
            }
        except Exception as e:
            logger.error(f"AES解密失败: {str(e)}")
            return {'error': 'AES解密失败，请检查密码和密文！'}

    @staticmethod
    def password_strength(password: str) -> Dict[str, Any]:
        """密码强度分析"""
        try:
            score = 0
            feedback = []

            # 长度检查
            length = len(password)
            if length >= 8:
                score += 1
            else:
                feedback.append('密码长度不足8位')

            if length >= 12:
                score += 1
            else:
                feedback.append('建议使用至少12位密码')

            # 字符类型检查
            has_lower = any(c.islower() for c in password)
            has_upper = any(c.isupper() for c in password)
            has_digit = any(c.isdigit() for c in password)
            has_special = any(c in '!@#$%^&*()_+-=[]{}|;:,.<>?' for c in password)

            char_types = sum([has_lower, has_upper, has_digit, has_special])
            score += min(char_types, 2)

            if not has_lower:
                feedback.append('缺少小写字母')
            if not has_upper:
                feedback.append('缺少大写字母')
            if not has_digit:
                feedback.append('缺少数字')
            if not has_special:
                feedback.append('缺少特殊字符')

            # 重复字符检查
            if len(set(password)) < len(password) / 2:
                feedback.append('密码中重复字符过多')
                score -= 1

            # 常见模式检查
            common_patterns = ['123', 'abc', 'password', 'qwerty']
            if any(pattern in password.lower() for pattern in common_patterns):
                feedback.append('密码包含常见模式')
                score -= 1

            # 确定强度等级
            score = max(0, min(4, score))
            strength_levels = ['非常弱', '弱', '中等', '强', '非常强']
            strength = strength_levels[score]

            results = {
                'strength': strength,
                'score': score,
                'max_score': 4,
                'length': length,
                'char_types': {
                    'lowercase': has_lower,
                    'uppercase': has_upper,
                    'digits': has_digit,
                    'special': has_special
                },
                'feedback': feedback
            }

            return {
                'result': strength,
                **results
            }
        except Exception as e:
            return {'error': f'密码强度分析失败: {str(e)}'}

    @staticmethod
    def generate_salt(length: int = 16) -> Dict[str, Any]:
        """生成随机盐值"""
        try:
            import os
            salt = os.urandom(length)
            salt_hex = salt.hex()
            return {
                'result': salt_hex,
                'length': length,
                'format': 'hex'
            }
        except Exception as e:
            return {'error': f'盐值生成失败: {str(e)}'}
