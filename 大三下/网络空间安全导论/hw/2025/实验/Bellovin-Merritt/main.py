import os
import time
import socket
import hashlib
import random
import string
from base64 import b64encode, b64decode
from Crypto import Random
from Crypto.Cipher import DES, AES
from Crypto.PublicKey import RSA
from Crypto.Cipher import PKCS1_v1_5 as PKCS1

HOST = 'localhost'
PORT = 9999
BUFFER_SIZE = 100000

class AESUtil:
    """
    AES encryption and decryption utility class using CBC mode and PKCS7 padding.
    """
    def __init__(self, secret):
        """
        Initialize AES utility.

        Args:
            secret (str): Secret key string.
        """
        self.block_size = 16
        self.key = hashlib.sha256(secret.encode()).digest()

    def pad(self, data):
        """
        Apply PKCS7 padding to plaintext.

        Args:
            data (str): Plaintext string.

        Returns:
            str: Padded string.
        """
        pad_len = self.block_size - len(data) % self.block_size
        return data + chr(pad_len) * pad_len

    @staticmethod
    def unpad(data):
        """
        Remove PKCS7 padding.

        Args:
            data (str): Padded string.

        Returns:
            str: Unpadded string.
        """
        return data[:-ord(data[-1])]

    def encrypt(self, plaintext):
        """
        Encrypt plaintext.

        Args:
            plaintext (str): Plaintext string.

        Returns:
            bytes: Base64 encoded ciphertext.
        """
        padded = self.pad(plaintext)
        iv = Random.new().read(self.block_size)
        cipher = AES.new(self.key, AES.MODE_CBC, iv)
        encrypted = cipher.encrypt(padded.encode())
        return b64encode(iv + encrypted)

    def decrypt(self, ciphertext):
        """
        Decrypt ciphertext.

        Args:
            ciphertext (bytes): Base64 encoded ciphertext.

        Returns:
            str: Decrypted plaintext string.
        """
        raw = b64decode(ciphertext)
        iv = raw[:self.block_size]
        cipher = AES.new(self.key, AES.MODE_CBC, iv)
        decrypted = cipher.decrypt(raw[self.block_size:]).decode("utf-8")
        return self.unpad(decrypted)

class DESUtil:
    """
    DES encryption and decryption utility class using CBC mode and PKCS7 padding.
    """
    def __init__(self, secret):
        """
        Initialize DES utility.

        Args:
            secret (str): 8-byte secret key string.
        """
        self.block_size = 8
        self.key = secret.encode()

    def pad(self, data):
        """
        Apply PKCS7 padding to plaintext.

        Args:
            data (str): Plaintext string.

        Returns:
            str: Padded string.
        """
        pad_len = self.block_size - len(data) % self.block_size
        return data + chr(pad_len) * pad_len

    @staticmethod
    def unpad(data):
        """
        Remove PKCS7 padding.

        Args:
            data (str): Padded string.

        Returns:
            str: Unpadded string.
        """
        return data[:-ord(data[-1])]

    def encrypt(self, plaintext):
        """
        Encrypt plaintext.

        Args:
            plaintext (str): Plaintext string.

        Returns:
            bytes: Base64 encoded ciphertext.
        """
        base64_text = b64encode(plaintext.encode('utf-8')).decode('utf-8')
        padded = self.pad(base64_text)
        iv = Random.new().read(self.block_size)
        cipher = DES.new(self.key, DES.MODE_CBC, iv)
        encrypted = cipher.encrypt(padded.encode('utf8'))
        return b64encode(iv + encrypted)

    def decrypt(self, ciphertext):
        """
        Decrypt ciphertext.

        Args:
            ciphertext (bytes): Base64 encoded ciphertext.

        Returns:
            str: Decrypted plaintext string.
        """
        raw = b64decode(ciphertext)
        iv = raw[:self.block_size]
        cipher = DES.new(self.key, DES.MODE_CBC, iv)
        decrypted = cipher.decrypt(raw[self.block_size:]).decode("utf-8")
        unpadded = self.unpad(decrypted)
        return b64decode(unpadded.encode('utf-8')).decode('utf-8')

class SecureClient:
    """
    Client implementation responsible for secure communication with the server.
    """
    def __init__(self, shared_secret):
        """
        Initialize client.

        Args:
            shared_secret (str): Shared secret key string.
        """
        self.shared_secret = shared_secret
        self.aes_util = AESUtil(self.shared_secret)

    def run(self):
        """
        Start the client, complete key agreement and secure communication.
        """
        sock = socket.socket()
        sock.connect((HOST, PORT))

        print("STEP 1: Client generates RSA key pair")
        random_gen = Random.new().read
        rsa_key = RSA.generate(1024, random_gen)
        public_key_pem = rsa_key.publickey().exportKey('PEM').decode('cp1252')

        encrypted_pubkey = self.aes_util.encrypt(public_key_pem)
        sock.sendall(encrypted_pubkey)
        print("[CLIENT] Public key sent.")

        session_key_msg = sock.recv(BUFFER_SIZE)
        session_key_content = self.aes_util.decrypt(session_key_msg)
        rsa_cipher = PKCS1.new(rsa_key)
        session_key_encrypted = b64decode(session_key_content.encode('ascii'))
        session_key = rsa_cipher.decrypt(session_key_encrypted, 0).decode('utf8')
        print('[CLIENT] Session key received:', session_key)
        des_util = DESUtil(session_key)

        print("STEP 2: Client generates random number")
        rand_num = ''.join(random.choices(string.digits, k=20))
        print('[CLIENT] Random number generated:', rand_num)
        encrypted_rand = des_util.encrypt(rand_num)
        print('[CLIENT] Sending random number.')
        sock.sendall(encrypted_rand)

        mixed_msg = sock.recv(BUFFER_SIZE)
        mixed_nums = des_util.decrypt(mixed_msg)
        print('[CLIENT] Mixed random numbers received:', mixed_nums)

        received_rand1 = mixed_nums[:20]
        assert rand_num == received_rand1, 'First random number verification failed'
        print('[CLIENT] First random number verified.')

        print("STEP 3: Client sends second random number")
        received_rand2 = mixed_nums[20:]
        print('[CLIENT] Second random number:', received_rand2)
        encrypted_rand2 = des_util.encrypt(received_rand2)
        print('[CLIENT] Sending second random number.')
        sock.sendall(encrypted_rand2)

        time.sleep(2)
        while True:
            msg = input("[CLIENT] Enter message: ")
            encrypted_msg = des_util.encrypt(msg)
            print('[CLIENT] Sending message.')
            sock.sendall(encrypted_msg)
            response = sock.recv(BUFFER_SIZE)
            if not response:
                break
            decrypted = des_util.decrypt(response)
            print('[CLIENT] Received:', decrypted)
            if decrypted == "exit":
                print("Connection closed.")
                break
            print()

class SecureServer:
    """
    Server implementation responsible for secure communication with the client.
    """
    def __init__(self, shared_secret):
        """
        Initialize server.

        Args:
            shared_secret (str): Shared secret key string.
        """
        self.shared_secret = shared_secret
        self.aes_util = AESUtil(self.shared_secret)

    def run(self):
        """
        Start the server, complete key agreement and secure communication.
        """
        sock = socket.socket()
        sock.bind((HOST, PORT))
        sock.listen()
        conn, addr = sock.accept()

        with conn:
            pubkey_msg = conn.recv(BUFFER_SIZE)
            pubkey_content = self.aes_util.decrypt(pubkey_msg)
            client_pubkey = RSA.importKey(pubkey_content.encode('cp1252'))
            print('[SERVER] Client public key received.')

            session_key = ''.join(random.choices(string.ascii_letters + string.digits, k=8))
            des_util = DESUtil(session_key)
            print('[SERVER] Session key generated:', session_key)
            rsa_cipher = PKCS1.new(client_pubkey)
            encrypted_session_key = rsa_cipher.encrypt(session_key.encode('utf8'))

            session_key_b64 = b64encode(encrypted_session_key).decode('ascii')
            encrypted_session_msg = self.aes_util.encrypt(session_key_b64)
            print('[SERVER] Sending session key.')
            conn.sendall(encrypted_session_msg)

            rand_msg = conn.recv(BUFFER_SIZE)
            rand_num = des_util.decrypt(rand_msg)
            print('[SERVER] Random number received from client:', rand_num)

            rand_num2 = ''.join(random.choices(string.digits, k=20))
            print('[SERVER] Second random number generated:', rand_num2)
            mixed_encrypted = des_util.encrypt(rand_num + rand_num2)
            print('[SERVER] Sending mixed random numbers.')
            conn.sendall(mixed_encrypted)

            rand2_msg = conn.recv(BUFFER_SIZE)
            received_rand2 = des_util.decrypt(rand2_msg)
            assert rand_num2 == received_rand2, 'Second random number verification failed'
            print('[SERVER] Second random number verified.\n')
            print("Secure connection established!\n")

            while True:
                data = conn.recv(BUFFER_SIZE)
                if not data:
                    break
                decrypted = des_util.decrypt(data)
                print('[SERVER] Received:', decrypted)
                if decrypted == "exit":
                    print("Connection closed.")
                    break
                print()
                msg = input("[SERVER] Enter message: ")
                encrypted_msg = des_util.encrypt(msg)
                print('[SERVER] Sending message.')
                conn.sendall(encrypted_msg)

if __name__ == "__main__":
    SHARED_KEY = "0000000000"  # Demo only
    pid = os.fork()
    if pid == 0:
        time.sleep(2)
        client = SecureClient(SHARED_KEY)
        client.run()
    else:
        server = SecureServer(SHARED_KEY)
        server.run()
