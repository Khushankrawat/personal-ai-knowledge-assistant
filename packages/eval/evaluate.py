import asyncio
import yaml
import time
import json
from typing import List, Dict, Any
from dataclasses import dataclass
from pathlib import Path
import httpx

@dataclass
class EvaluationResult:
    question_id: str
    question: str
    category: str
    response: str
    citations: List[Dict[str, Any]]
    latency_ms: float
    citation_coverage: float
    refusal_detected: bool
    keywords_found: List[str]
    keywords_missing: List[str]

class EvaluationHarness:
    """Evaluation harness for the AI Knowledge Assistant"""
    
    def __init__(self, api_base_url: str = "http://localhost:8080"):
        self.api_base_url = api_base_url
        self.client = httpx.AsyncClient(timeout=60.0)
        
    async def load_questions(self, questions_file: str) -> List[Dict[str, Any]]:
        """Load canonical questions from YAML file"""
        with open(questions_file, 'r') as f:
            data = yaml.safe_load(f)
        return data['questions']
    
    async def evaluate_question(self, question_data: Dict[str, Any]) -> EvaluationResult:
        """Evaluate a single question"""
        start_time = time.time()
        
        try:
            # Send query to API
            response = await self.client.post(
                f"{self.api_base_url}/api/v1/chat/query",
                json={
                    "query": question_data["question"],
                    "filters": {}
                }
            )
            
            if response.status_code != 200:
                raise Exception(f"API returned status {response.status_code}")
            
            # Parse streaming response
            full_response = ""
            citations = []
            
            async for line in response.aiter_lines():
                if line.strip():
                    try:
                        data = json.loads(line)
                        if data.get("token"):
                            full_response += data["token"]
                        if data.get("citations"):
                            citations = data["citations"]
                        if data.get("done"):
                            break
                    except json.JSONDecodeError:
                        continue
            
            latency_ms = (time.time() - start_time) * 1000
            
            # Analyze response
            citation_coverage = len(citations) / max(1, len(question_data.get("expected_keywords", [])))
            refusal_detected = self._detect_refusal(full_response)
            keywords_found, keywords_missing = self._analyze_keywords(
                full_response, question_data.get("expected_keywords", [])
            )
            
            return EvaluationResult(
                question_id=question_data["id"],
                question=question_data["question"],
                category=question_data["category"],
                response=full_response,
                citations=citations,
                latency_ms=latency_ms,
                citation_coverage=citation_coverage,
                refusal_detected=refusal_detected,
                keywords_found=keywords_found,
                keywords_missing=keywords_missing
            )
            
        except Exception as e:
            return EvaluationResult(
                question_id=question_data["id"],
                question=question_data["question"],
                category=question_data["category"],
                response=f"Error: {str(e)}",
                citations=[],
                latency_ms=(time.time() - start_time) * 1000,
                citation_coverage=0.0,
                refusal_detected=True,
                keywords_found=[],
                keywords_missing=question_data.get("expected_keywords", [])
            )
    
    def _detect_refusal(self, response: str) -> bool:
        """Detect if the response indicates refusal or lack of information"""
        refusal_indicators = [
            "don't know", "don't have", "insufficient", "not found",
            "no information", "can't find", "unable to", "not available"
        ]
        response_lower = response.lower()
        return any(indicator in response_lower for indicator in refusal_indicators)
    
    def _analyze_keywords(self, response: str, expected_keywords: List[str]) -> tuple:
        """Analyze which expected keywords are found in the response"""
        response_lower = response.lower()
        found = []
        missing = []
        
        for keyword in expected_keywords:
            if keyword.lower() in response_lower:
                found.append(keyword)
            else:
                missing.append(keyword)
        
        return found, missing
    
    async def run_evaluation(self, questions_file: str) -> List[EvaluationResult]:
        """Run evaluation on all questions"""
        questions = await self.load_questions(questions_file)
        results = []
        
        print(f"Running evaluation on {len(questions)} questions...")
        
        for i, question_data in enumerate(questions):
            print(f"Evaluating question {i+1}/{len(questions)}: {question_data['id']}")
            result = await self.evaluate_question(question_data)
            results.append(result)
            
            # Small delay between requests
            await asyncio.sleep(1)
        
        return results
    
    def generate_report(self, results: List[EvaluationResult]) -> str:
        """Generate markdown evaluation report"""
        total_questions = len(results)
        avg_latency = sum(r.latency_ms for r in results) / total_questions
        avg_citation_coverage = sum(r.citation_coverage for r in results) / total_questions
        refusal_rate = sum(1 for r in results if r.refusal_detected) / total_questions
        
        # Category breakdown
        categories = {}
        for result in results:
            if result.category not in categories:
                categories[result.category] = []
            categories[result.category].append(result)
        
        report = f"""# AI Knowledge Assistant Evaluation Report

## Summary
- **Total Questions**: {total_questions}
- **Average Latency**: {avg_latency:.1f}ms
- **Average Citation Coverage**: {avg_citation_coverage:.2f}
- **Refusal Rate**: {refusal_rate:.2%}

## Category Breakdown
"""
        
        for category, category_results in categories.items():
            category_avg_latency = sum(r.latency_ms for r in category_results) / len(category_results)
            category_refusal_rate = sum(1 for r in category_results if r.refusal_detected) / len(category_results)
            
            report += f"""
### {category.title()}
- **Questions**: {len(category_results)}
- **Average Latency**: {category_avg_latency:.1f}ms
- **Refusal Rate**: {category_refusal_rate:.2%}
"""
        
        report += "\n## Detailed Results\n"
        
        for result in results:
            report += f"""
### {result.question_id}
**Question**: {result.question}
**Category**: {result.category}
**Latency**: {result.latency_ms:.1f}ms
**Citations**: {len(result.citations)}
**Refusal Detected**: {result.refusal_detected}
**Keywords Found**: {', '.join(result.keywords_found)}
**Keywords Missing**: {', '.join(result.keywords_missing)}
**Response**: {result.response[:200]}{'...' if len(result.response) > 200 else ''}
"""
        
        return report
    
    async def close(self):
        """Close the HTTP client"""
        await self.client.aclose()

async def main():
    """Main evaluation function"""
    harness = EvaluationHarness()
    
    try:
        # Run evaluation
        questions_file = Path(__file__).parent / "data" / "canonical_questions.yaml"
        results = await harness.run_evaluation(str(questions_file))
        
        # Generate report
        report = harness.generate_report(results)
        
        # Save report
        report_file = Path(__file__).parent / "evaluation_report.md"
        with open(report_file, 'w') as f:
            f.write(report)
        
        print(f"Evaluation complete! Report saved to {report_file}")
        print("\n" + "="*50)
        print(report)
        
    finally:
        await harness.close()

if __name__ == "__main__":
    asyncio.run(main())
