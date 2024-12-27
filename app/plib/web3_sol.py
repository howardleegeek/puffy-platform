from base58 import b58decode
from nacl.signing import VerifyKey
from nacl.exceptions import BadSignatureError

class SolSignatureVerifier:
        
    def verify(self, message: bytes, signature: str, public_key: str) -> bool:
        try:
            # Decode the base58 public key and signature
            decoded_public_key = b58decode(public_key)
            decoded_signature = b58decode(signature)
            
            # Create a VerifyKey instance from the public key
            verify_key = VerifyKey(decoded_public_key)
            
            # Verify the signature
            verify_key.verify(message, decoded_signature)
            return True
            
        except BadSignatureError:
            return False
        except Exception as e:
            raise ValueError(f"Invalid input: {str(e)}")


if __name__ == '__main__':
    verifier = SolSignatureVerifier()
    message = b"Hello, world!"
    signature = "signature"
    public_key = "public_key"
    
    result = verifier.verify(message, signature, public_key)
    print(result)