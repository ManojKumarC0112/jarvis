import hashlib
import random
from typing import List

class EmbeddingService:
    async def generate_embedding(self, text: str) -> List[float]:
        # Hash text to get a deterministic seed
        hash_digest = hashlib.sha256(text.encode("utf-8")).digest()
        seed_value = int.from_bytes(hash_digest, "big")
        
        # Seed local generator to avoid modifying global random state
        local_random = random.Random(seed_value)
        
        # Generate 768-float list (Gemini embedding size)
        vector = [local_random.uniform(-1.0, 1.0) for _ in range(768)]
        
        # Normalize vector to unit length (for cosine distance)
        norm = sum(x*x for x in vector) ** 0.5
        if norm > 0:
            vector = [x / norm for x in vector]
            
        return vector
