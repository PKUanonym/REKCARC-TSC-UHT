import random
from sympy import isprime
from gmpy2 import invert

def generate_prime(bits=1024):
    """
    Generate a prime number with the specified number of bits.

    Args:
        bits (int): The bit length of the prime number to generate.

    Returns:
        int: A prime number of the given bit length.
    """
    while True:
        candidate = random.getrandbits(bits)
        if isprime(candidate):
            return candidate

def compute_gcd(a, b):
    """
    Compute the greatest common divisor (GCD) of two integers.

    Args:
        a (int): First integer.
        b (int): Second integer.

    Returns:
        int: The GCD of a and b.
    """
    while b:
        a, b = b, a % b
    return a

def compute_lcm(a, b):
    """
    Compute the least common multiple (LCM) of two integers.

    Args:
        a (int): First integer.
        b (int): Second integer.

    Returns:
        int: The LCM of a and b.
    """
    return abs(a * b) // compute_gcd(a, b)

def L_function(x, n):
    """
    L function used in Paillier cryptosystem.

    Args:
        x (int): The input value.
        n (int): The modulus.

    Returns:
        int: The result of the L function.
    """
    return (x - 1) // n

class Paillier:
    """
    Implementation of the Paillier cryptosystem for secure voting.

    Attributes:
        max_voters (int): Maximum number of voters.
        max_candidates (int): Maximum number of candidates.
        public_key (dict): The public key {'n': n, 'g': g}.
        private_key (dict): The private key {'lam': lam, 'mu': mu}.
    """
    def __init__(self, max_voters, max_candidates):
        """
        Initialize the Paillier cryptosystem and generate keys.

        Args:
            max_voters (int): Maximum number of voters.
            max_candidates (int): Maximum number of candidates.
        """
        self.max_voters = max_voters
        self.max_candidates = max_candidates

        p = generate_prime()
        q = generate_prime()
        n = p * q
        lam = compute_lcm(p - 1, q - 1)
        n_square = n * n

        # Select g such that gcd(L(g^λ mod n^2), n) == 1
        while True:
            g = random.randint(1, n_square - 1)
            l_val = L_function(pow(g, lam, n_square), n)
            if compute_gcd(l_val, n) == 1:
                break

        mu = invert(L_function(pow(g, lam, n_square), n), n)

        self.public_key = {'n': n, 'g': g}
        self.private_key = {'lam': lam, 'mu': mu}

    def encrypt(self, plaintext):
        """
        Encrypt a plaintext integer using the public key.

        Args:
            plaintext (int): The plaintext to encrypt.

        Returns:
            int: The encrypted ciphertext.
        """
        n = self.public_key['n']
        g = self.public_key['g']
        n_square = n * n
        r = random.randint(1, n - 1)
        c1 = pow(g, plaintext, n_square)
        c2 = pow(r, n, n_square)
        ciphertext = (c1 * c2) % n_square
        return ciphertext

    def decrypt(self, ciphertext):
        """
        Decrypt a ciphertext integer using the private key.

        Args:
            ciphertext (int): The ciphertext to decrypt.

        Returns:
            int: The decrypted plaintext.
        """
        lam = self.private_key['lam']
        mu = self.private_key['mu']
        n = self.public_key['n']
        n_square = n * n
        l_val = L_function(pow(ciphertext, lam, n_square), n)
        plaintext = (l_val * mu) % n
        return plaintext

    def vote(self):
        """
        Collect votes from all voters, encrypt, and aggregate them.

        Returns:
            int: The aggregated ciphertext of all votes.
        """
        n_square = self.public_key['n'] ** 2
        aggregate_cipher = 1
        print("Voting starts now!")
        for voter_idx in range(self.max_voters):
            vote_id = int(input(f"Voter {voter_idx + 1} votes: "))
            print(f"Candidate {vote_id}")
            vote_value = (self.max_voters + 1) ** vote_id
            encrypted_vote = self.encrypt(vote_value)
            aggregate_cipher = (aggregate_cipher * encrypted_vote) % n_square
        return aggregate_cipher

    def get_result(self, aggregate_cipher):
        """
        Decrypt the aggregated ciphertext and print the voting results.

        Args:
            aggregate_cipher (int): The aggregated ciphertext of all votes.

        Returns:
            None
        """
        decrypted = self.decrypt(aggregate_cipher)
        print("=" * 20)
        print("Voting Results:")
        for candidate_idx in range(self.max_candidates):
            votes = decrypted % (self.max_voters + 1)
            print(f"Candidate {candidate_idx}: {votes} votes")
            decrypted //= (self.max_voters + 1)
        print("END")

if __name__ == "__main__":
    """
    Main entry point for the Paillier voting system.
    """
    num_voters = 20
    num_candidates = 10
    paillier_system = Paillier(num_voters, num_candidates)
    final_cipher = paillier_system.vote()
    paillier_system.get_result(final_cipher)
