from base58 import b58decode
from nacl.signing import VerifyKey
from nacl.exceptions import BadSignatureError
import logging


logger = logging.getLogger(__name__)


class SolSignatureVerifier:
        
    def verify(self, message: bytes, signature: str, public_key: str) -> bool:
        try:
            # Decode the base58 public key and signature
            decoded_public_key = b58decode(public_key)
            decoded_signature = b58decode(signature)
            
            # Create a VerifyKey instance from the public key
            verify_key = VerifyKey(bytes(decoded_public_key))
            
            # Verify the signature
            verify_key.verify(message, bytes(decoded_signature))
            return True
            
        except BadSignatureError as err:
            logger.info("invalid signature %s %s %s", public_key, signature, err)
            return False
        except Exception as err:
            logger.info("verify signature failed %s %s %s", public_key, signature, err)

if __name__ == '__main__':
    verifier = SolSignatureVerifier()
    message = b"Hello, world!"
    signature = "signature"
    public_key = "public_key"
    
    result = verifier.verify(message, signature, public_key)
    print(result)
