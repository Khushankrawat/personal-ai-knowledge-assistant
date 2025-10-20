import pytest
import asyncio
from pathlib import Path
from evaluate import EvaluationHarness, EvaluationResult

@pytest.fixture
def event_loop():
    """Create an instance of the default event loop for the test session."""
    loop = asyncio.get_event_loop_policy().new_event_loop()
    yield loop
    loop.close()

@pytest.fixture
async def harness():
    """Create evaluation harness instance"""
    harness = EvaluationHarness()
    yield harness
    await harness.close()

@pytest.mark.asyncio
async def test_load_questions(harness):
    """Test loading questions from YAML file"""
    questions_file = Path(__file__).parent.parent / "data" / "canonical_questions.yaml"
    questions = await harness.load_questions(str(questions_file))
    
    assert len(questions) > 0
    assert all("id" in q for q in questions)
    assert all("question" in q for q in questions)
    assert all("category" in q for q in questions)

@pytest.mark.asyncio
async def test_detect_refusal(harness):
    """Test refusal detection"""
    assert harness._detect_refusal("I don't know the answer")
    assert harness._detect_refusal("I don't have enough information")
    assert not harness._detect_refusal("Here is the answer to your question")

@pytest.mark.asyncio
async def test_analyze_keywords(harness):
    """Test keyword analysis"""
    response = "This is about machine learning and artificial intelligence"
    expected_keywords = ["machine learning", "AI", "data science"]
    
    found, missing = harness._analyze_keywords(response, expected_keywords)
    
    assert "machine learning" in found
    assert "AI" not in found  # Case sensitive
    assert "data science" in missing

@pytest.mark.asyncio
async def test_generate_report(harness):
    """Test report generation"""
    results = [
        EvaluationResult(
            question_id="test1",
            question="Test question?",
            category="test",
            response="Test response",
            citations=[],
            latency_ms=100.0,
            citation_coverage=0.5,
            refusal_detected=False,
            keywords_found=["test"],
            keywords_missing=["missing"]
        )
    ]
    
    report = harness.generate_report(results)
    
    assert "AI Knowledge Assistant Evaluation Report" in report
    assert "Total Questions: 1" in report
    assert "test1" in report
