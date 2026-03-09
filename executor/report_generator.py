"""Generate HTML reports from test execution results."""

from pathlib import Path
from typing import Dict, Any, List
from datetime import datetime
from jinja2 import Template
from loguru import logger


class ReportGenerator:
    """Generate comprehensive HTML test reports."""

    def __init__(self) -> None:
        """Initialize the report generator."""
        self.reports_dir = Path("test_results/reports")
        self.reports_dir.mkdir(parents=True, exist_ok=True)
        logger.info("ReportGenerator initialized")

    def generate_report(
        self,
        test_results: Dict[str, Any],
        test_suite_name: str = "Salesforce Test Suite"
    ) -> Path:
        """
        Generate HTML report from test results.

        Args:
            test_results: Test execution results
            test_suite_name: Name of the test suite

        Returns:
            Path to generated HTML report
        """
        logger.info("Generating test execution report")
        
        report_data = {
            'suite_name': test_suite_name,
            'timestamp': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            'total_tests': test_results.get('total', 0),
            'passed': test_results.get('passed', 0),
            'failed': test_results.get('failed', 0),
            'skipped': test_results.get('skipped', 0),
            'duration': test_results.get('duration', 0),
            'pass_rate': self._calculate_pass_rate(test_results),
            'tests': test_results.get('tests', [])
        }
        
        html_content = self._render_html(report_data)
        
        # Save report
        report_path = self.reports_dir / f"summary_{datetime.now().strftime('%Y%m%d_%H%M%S')}.html"
        report_path.write_text(html_content, encoding='utf-8')
        
        logger.success(f"Report generated: {report_path}")
        return report_path

    def _calculate_pass_rate(self, results: Dict[str, Any]) -> float:
        """Calculate test pass rate percentage."""
        total = results.get('total', 0)
        if total == 0:
            return 0.0
        passed = results.get('passed', 0)
        return (passed / total) * 100.0

    def _render_html(self, data: Dict[str, Any]) -> str:
        """Render HTML report from template."""
        template_str = """
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{{ suite_name }} - Test Report</title>
    <style>
        * {
            margin: 0;
            padding: 0;
            box-sizing: border-box;
        }
        body {
            font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            min-height: 100vh;
            padding: 20px;
        }
        .container {
            max-width: 1200px;
            margin: 0 auto;
            background: white;
            border-radius: 12px;
            box-shadow: 0 20px 60px rgba(0,0,0,0.3);
            overflow: hidden;
        }
        .header {
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white;
            padding: 40px;
            text-align: center;
        }
        .header h1 {
            font-size: 2.5em;
            margin-bottom: 10px;
        }
        .header p {
            font-size: 1.1em;
            opacity: 0.9;
        }
        .summary {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
            gap: 20px;
            padding: 40px;
            background: #f8f9fa;
        }
        .metric {
            background: white;
            padding: 25px;
            border-radius: 8px;
            text-align: center;
            box-shadow: 0 2px 8px rgba(0,0,0,0.1);
            transition: transform 0.2s;
        }
        .metric:hover {
            transform: translateY(-5px);
        }
        .metric-value {
            font-size: 3em;
            font-weight: bold;
            margin: 10px 0;
        }
        .metric-label {
            color: #6c757d;
            text-transform: uppercase;
            font-size: 0.9em;
            letter-spacing: 1px;
        }
        .metric.passed .metric-value { color: #28a745; }
        .metric.failed .metric-value { color: #dc3545; }
        .metric.skipped .metric-value { color: #ffc107; }
        .metric.total .metric-value { color: #007bff; }
        .pass-rate {
            padding: 30px 40px;
            background: white;
            border-top: 3px solid #dee2e6;
        }
        .pass-rate-bar {
            background: #e9ecef;
            height: 40px;
            border-radius: 20px;
            overflow: hidden;
            position: relative;
        }
        .pass-rate-fill {
            height: 100%;
            background: linear-gradient(90deg, #28a745 0%, #20c997 100%);
            transition: width 1s ease-out;
            display: flex;
            align-items: center;
            justify-content: center;
            color: white;
            font-weight: bold;
            font-size: 1.1em;
        }
        .tests {
            padding: 40px;
        }
        .tests h2 {
            margin-bottom: 20px;
            color: #333;
        }
        .test-item {
            background: #f8f9fa;
            padding: 20px;
            margin-bottom: 15px;
            border-radius: 8px;
            border-left: 4px solid #dee2e6;
        }
        .test-item.passed {
            border-left-color: #28a745;
            background: #d4edda;
        }
        .test-item.failed {
            border-left-color: #dc3545;
            background: #f8d7da;
        }
        .test-item.skipped {
            border-left-color: #ffc107;
            background: #fff3cd;
        }
        .test-name {
            font-weight: bold;
            margin-bottom: 5px;
            font-size: 1.1em;
        }
        .test-status {
            display: inline-block;
            padding: 4px 12px;
            border-radius: 12px;
            font-size: 0.85em;
            font-weight: bold;
            text-transform: uppercase;
            margin-left: 10px;
        }
        .test-status.passed {
            background: #28a745;
            color: white;
        }
        .test-status.failed {
            background: #dc3545;
            color: white;
        }
        .test-status.skipped {
            background: #ffc107;
            color: #333;
        }
        .test-duration {
            color: #6c757d;
            font-size: 0.9em;
            margin-top: 5px;
        }
        .test-error {
            margin-top: 10px;
            padding: 15px;
            background: white;
            border-radius: 4px;
            font-family: 'Courier New', monospace;
            font-size: 0.85em;
            color: #721c24;
            white-space: pre-wrap;
            word-break: break-word;
        }
        .footer {
            background: #343a40;
            color: white;
            text-align: center;
            padding: 20px;
            font-size: 0.9em;
        }
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1>🎭 {{ suite_name }}</h1>
            <p>Generated on {{ timestamp }}</p>
        </div>

        <div class="summary">
            <div class="metric total">
                <div class="metric-label">Total Tests</div>
                <div class="metric-value">{{ total_tests }}</div>
            </div>
            <div class="metric passed">
                <div class="metric-label">Passed</div>
                <div class="metric-value">{{ passed }}</div>
            </div>
            <div class="metric failed">
                <div class="metric-label">Failed</div>
                <div class="metric-value">{{ failed }}</div>
            </div>
            <div class="metric skipped">
                <div class="metric-label">Skipped</div>
                <div class="metric-value">{{ skipped }}</div>
            </div>
        </div>

        <div class="pass-rate">
            <h3 style="margin-bottom: 15px;">Pass Rate</h3>
            <div class="pass-rate-bar">
                <div class="pass-rate-fill" style="width: {{ pass_rate }}%;">
                    {{ "%.1f"|format(pass_rate) }}%
                </div>
            </div>
        </div>

        <div class="tests">
            <h2>Test Results ({{ tests|length }})</h2>
            {% if tests %}
                {% for test in tests %}
                <div class="test-item {{ test.outcome }}">
                    <div class="test-name">
                        {{ test.name }}
                        <span class="test-status {{ test.outcome }}">{{ test.outcome }}</span>
                    </div>
                    <div class="test-duration">
                        ⏱️ Duration: {{ "%.2f"|format(test.duration) }}s
                    </div>
                    {% if test.error %}
                    <div class="test-error">{{ test.error }}</div>
                    {% endif %}
                </div>
                {% endfor %}
            {% else %}
                <p style="color: #6c757d; text-align: center; padding: 40px;">No test results available</p>
            {% endif %}
        </div>

        <div class="footer">
            <p>Generated by AI-Driven Test Case Generation System</p>
            <p>Total Execution Time: {{ "%.2f"|format(duration) }}s</p>
        </div>
    </div>
</body>
</html>
        """
        
        template = Template(template_str)
        return template.render(**data)