import unittest
from app.similarity import rank, tokens

class SimilarityTests(unittest.TestCase):
    def test_identical_documents_rank_high(self):
        score = rank("database connection timeout", ["database connection timeout"])[0]
        self.assertGreater(score, 0.99)

    def test_empty_query_returns_zero_scores(self):
        self.assertEqual(rank("", ["some bug"]), [0.0])

    def test_tokenization_removes_common_stop_words(self):
        self.assertEqual(tokens("the user crashes"), ["crash"])

if __name__ == "__main__":
    unittest.main()
