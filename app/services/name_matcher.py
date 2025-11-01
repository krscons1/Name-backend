from typing import List, Tuple, Dict, Optional, Set
import rapidfuzz
from rapidfuzz import fuzz, process
from phonetics import metaphone  # Make sure to install: pip install phonetics
import logging
from dataclasses import dataclass
from functools import lru_cache

logger = logging.getLogger(__name__)

@dataclass
class MatchResult:
    """Represents a name match result with score and metadata."""
    original: str
    matched_name: str
    score: float
    phonetic_similarity: float
    is_exact_match: bool
    is_phonetic_match: bool
    metadata: Optional[dict] = None

    def to_dict(self) -> dict:
        """Convert match result to dictionary."""
        return {
            'original': self.original,
            'matched_name': self.matched_name,
            'score': self.score,
            'phonetic_similarity': self.phonetic_similarity,
            'is_exact_match': self.is_exact_match,
            'is_phonetic_match': self.is_phonetic_match,
            'metadata': self.metadata or {}
        }

class NameMatcher:
    """Service for matching names using fuzzy and phonetic matching."""
    
    def __init__(self, names: List[Tuple[str, dict]] = None, min_score: float = 80.0):
        """
        Initialize the name matcher with a list of (name, metadata) tuples.
        
        Args:
            names: List of tuples containing (name, metadata_dict)
            min_score: Minimum score (0-100) to consider a match
        """
        self.names: List[Tuple[str, dict]] = names or []
        self.min_score: float = min_score
        self.name_index: Dict[str, dict] = {}
        self.phonetic_index: Dict[str, List[str]] = {}
        
        # Build indexes
        for name, meta in self.names:
            self.add_name(name, meta)
    
    def add_name(self, name: str, metadata: dict = None) -> None:
        """
        Add a name to the matcher's index.
        
        Args:
            name: Name to add
            metadata: Optional metadata associated with the name
        """
        if not name or not isinstance(name, str):
            logger.warning(f"Invalid name provided: {name}")
            return
            
        name_lower = name.lower().strip()
        if not name_lower:
            return
            
        self.name_index[name_lower] = metadata or {}
        
        # Create phonetic representation
        phonetic = self._get_phonetic(name_lower)
        if phonetic not in self.phonetic_index:
            self.phonetic_index[phonetic] = []
        self.phonetic_index[phonetic].append(name_lower)
    
    @lru_cache(maxsize=10000)
    def _get_phonetic(self, name: str) -> str:
        """
        Get phonetic representation of a name using Metaphone algorithm.
        
        Args:
            name: Name to get phonetic representation for
            
        Returns:
            str: Phonetic representation of the name
        """
        try:
            return metaphone(name)
        except Exception as e:
            logger.error(f"Error generating phonetic for '{name}': {str(e)}")
            return ""
    
    def _exact_match(self, query: str) -> Optional[MatchResult]:
        """
        Check for exact match (case-insensitive).
        
        Args:
            query: Name to search for
            
        Returns:
            Optional[MatchResult]: Match result if found, None otherwise
        """
        query_lower = query.lower().strip()
        if query_lower in self.name_index:
            return MatchResult(
                original=query,
                matched_name=query_lower,
                score=100.0,
                phonetic_similarity=100.0,
                is_exact_match=True,
                is_phonetic_match=True,
                metadata=self.name_index[query_lower].copy()
            )
        return None
    
    def _get_potential_matches(self, query_phonetic: str, threshold: float = 0.7) -> Set[str]:
        """Get potential matches using phonetic index."""
        potential_matches = set()
        for phonetic, names in self.phonetic_index.items():
            if self._phonetic_similarity(query_phonetic, phonetic) > threshold:
                potential_matches.update(names)
        return potential_matches
    
    def _fuzzy_match(self, query: str) -> List[MatchResult]:
        """
        Find fuzzy matches using RapidFuzz.
        
        Args:
            query: Name to search for
            
        Returns:
            List[MatchResult]: List of match results sorted by score (descending)
        """
        query_lower = query.lower().strip()
        query_phonetic = self._get_phonetic(query_lower)
        
        # Get potential matches using phonetic index first
        potential_matches = self._get_potential_matches(query_phonetic)
        names_to_search = list(potential_matches) if potential_matches else list(self.name_index.keys())
        
        # Get fuzzy matches
        matches = process.extract(
            query_lower,
            names_to_search,
            scorer=fuzz.token_sort_ratio,  # Token sort ratio works well for out-of-order words
            score_cutoff=self.min_score
        )
        
        results = []
        for name, score, _ in matches:
            phonetic_sim = self._phonetic_similarity(
                query_phonetic,
                self._get_phonetic(name)
            )
            
            # Adjust score based on phonetic similarity (70% string similarity, 30% phonetic)
            adjusted_score = (score * 0.7) + (phonetic_sim * 30)
            
            results.append(MatchResult(
                original=query,
                matched_name=name,
                score=min(100.0, adjusted_score),  # Cap at 100
                phonetic_similarity=phonetic_sim * 100,
                is_exact_match=False,
                is_phonetic_match=phonetic_sim > 0.8,
                metadata=self.name_index.get(name, {}).copy()
            ))
        
        return sorted(results, key=lambda x: x.score, reverse=True)
    
    @staticmethod
    def _phonetic_similarity(phonetic1: str, phonetic2: str) -> float:
        """
        Calculate phonetic similarity between two phonetic representations.
        
        Args:
            phonetic1: First phonetic string
            phonetic2: Second phonetic string
            
        Returns:
            float: Similarity score between 0 and 1
        """
        if not phonetic1 or not phonetic2:
            return 0.0
            
        # Simple Jaccard similarity on character bigrams
        def get_bigrams(s: str) -> Set[str]:
            return {s[i:i+2] for i in range(len(s)-1)}
            
        bigrams1 = get_bigrams(phonetic1)
        bigrams2 = get_bigrams(phonetic2)
        
        if not bigrams1 and not bigrams2:
            return 1.0
            
        intersection = len(bigrams1.intersection(bigrams2))
        union = len(bigrams1.union(bigrams2))
        
        return intersection / union if union > 0 else 0.0
    
    def find_matches(self, query: str, limit: int = 5) -> List[MatchResult]:
        """
        Find matches for a query string.
        
        Args:
            query: The name to search for
            limit: Maximum number of matches to return
            
        Returns:
            List of MatchResult objects sorted by score (highest first)
        """
        if not query or not isinstance(query, str):
            return []
            
        # First try exact match
        exact_match = self._exact_match(query)
        if exact_match:
            return [exact_match]
        
        # Then try fuzzy matching
        try:
            fuzzy_matches = self._fuzzy_match(query)
            return fuzzy_matches[:limit]
        except Exception as e:
            logger.error(f"Error finding matches for '{query}': {str(e)}")
            return []
    
    def batch_match(self, queries: List[str], limit: int = 5) -> Dict[str, List[dict]]:
        """
        Find matches for multiple queries in batch.
        
        Args:
            queries: List of names to search for
            limit: Maximum number of matches to return per query
            
        Returns:
            Dictionary mapping each query to its list of match results (as dicts)
        """
        if not isinstance(queries, list):
            return {}
            
        results = {}
        for query in queries:
            matches = self.find_matches(query, limit)
            results[query] = [match.to_dict() for match in matches]
            
        return results

# Example usage
if __name__ == "__main__":
    # Configure logging
    logging.basicConfig(level=logging.INFO)
    
    # Example names with metadata
    names_with_meta = [
        ("John Doe", {"id": 1, "origin": "English", "gender": "male"}),
        ("Jon Doe", {"id": 2, "origin": "English", "gender": "male"}),
        ("Juan Pérez", {"id": 3, "origin": "Spanish", "gender": "male"}),
        ("Jean Dupont", {"id": 4, "origin": "French", "gender": "male"}),
        ("Jane Smith", {"id": 5, "origin": "English", "gender": "female"}),
    ]
    
    try:
        # Initialize matcher
        matcher = NameMatcher(names_with_meta)
        
        # Test matching
        test_names = ["John D.", "Jane S", "Jon Doe", "Unknown Name"]
        
        for name in test_names:
            print(f"\nMatching: {name}")
            matches = matcher.find_matches(name)
            
            if not matches:
                print(f"  No matches found for '{name}'")
                continue
                
            for match in matches:
                print(f"  Match: {match.matched_name} (Score: {match.score:.1f}, "
                      f"Phonetic: {match.phonetic_similarity:.1f}%)")
                print(f"    Metadata: {match.metadata}")
                
    except Exception as e:
        logger.error(f"Error in example usage: {str(e)}", exc_info=True)
