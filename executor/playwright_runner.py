"""Playwright test runner for executing generated test scripts."""

import subprocess
import json
import sys
from pathlib import Path
from typing import List, Dict, Any
from datetime import datetime
from loguru import logger
from .test_config import test_config


class PlaywrightRunner:
    """Execute Playwright test scripts and collect results."""

    def __init__(self) -> None:
        """Initialize the Playwright runner."""
        self.results_dir = Path("test_results")
        self.screenshots_dir = self.results_dir / "screenshots"
        self.videos_dir = self.results_dir / "videos"
        self.reports_dir = self.results_dir / "reports"
        
        # Create directories
        for directory in [self.results_dir, self.screenshots_dir, 
                         self.videos_dir, self.reports_dir]:
            directory.mkdir(parents=True, exist_ok=True)
        
        logger.info("PlaywrightRunner initialized")

    def run_tests(
        self, 
        script_paths: List[Path],
        headless: bool = None,
        parallel: bool = False
    ) -> Dict[str, Any]:
        """
        Run Playwright tests.

        Args:
            script_paths: List of test script paths
            headless: Run in headless mode (None = use config)
            parallel: Run tests in parallel

        Returns:
            Test execution results
        """
        # Validate inputs
        if not script_paths:
            logger.error("No script paths provided")
            return {
                'total': 0,
                'passed': 0,
                'failed': 0,
                'skipped': 0,
                'duration': 0.0,
                'exit_code': -1,
                'tests': [],
                'error': 'No script paths provided'
            }
        
        # Ensure script_paths is a list
        if not isinstance(script_paths, list):
            logger.error(f"script_paths must be a list, got {type(script_paths)}")
            return {
                'total': 0,
                'passed': 0,
                'failed': 0,
                'skipped': 0,
                'duration': 0.0,
                'exit_code': -1,
                'tests': [],
                'error': f'Invalid script_paths type: {type(script_paths)}'
            }
        
        # Verify scripts exist
        valid_scripts = []
        for path in script_paths:
            path_obj = Path(path) if not isinstance(path, Path) else path
            if path_obj.exists():
                valid_scripts.append(path_obj)
            else:
                logger.warning(f"Script not found: {path}")
        
        if not valid_scripts:
            logger.error("No valid script files found")
            return {
                'total': 0,
                'passed': 0,
                'failed': 0,
                'skipped': 0,
                'duration': 0.0,
                'exit_code': -1,
                'tests': [],
                'error': 'No valid script files found'
            }
        
        if headless is None:
            headless = test_config.headless
        
        logger.info(f"Running {len(valid_scripts)} Playwright tests")
        
        # Build pytest command
        cmd = self._build_pytest_command(valid_scripts, headless, parallel)
        
        # Execute tests
        start_time = datetime.now()
        
        try:
            logger.info(f"Executing command: {' '.join(cmd)}")
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                cwd=Path.cwd()
            )
            
            end_time = datetime.now()
            duration = (end_time - start_time).total_seconds()
            
            logger.info(f"Test execution finished with exit code: {result.returncode}")
            logger.debug(f"STDOUT: {result.stdout[:500]}")
            logger.debug(f"STDERR: {result.stderr[:500]}")
            
            # Parse results
            test_results = self._parse_results(result, duration)
            
            if result.returncode == 0:
                logger.success(
                    f"Test execution completed: "
                    f"{test_results['passed']}/{test_results['total']} passed"
                )
            else:
                logger.error(
                    f"Test execution failed: exit={result.returncode}, "
                    f"{test_results['passed']}/{test_results['total']} passed, "
                    f"{test_results.get('failed', 0)} failed/errors"
                )
                failed_tests = [
                    t for t in test_results.get('tests', [])
                    if t.get('outcome') in {'failed', 'error'}
                ]
                for test in failed_tests[:3]:
                    err = (test.get('error') or '').strip().replace('\n', ' | ')
                    logger.error(f"Failure detail: {test.get('name')} -> {err[:400]}")
            
            return test_results
            
        except Exception as e:
            logger.error(f"Test execution failed: {e}")
            import traceback
            logger.error(traceback.format_exc())
            return {
                'total': 0,
                'passed': 0,
                'failed': 0,
                'skipped': 0,
                'duration': 0.0,
                'exit_code': -1,
                'tests': [],
                'error': str(e)
            }

    def _build_pytest_command(
        self,
        script_paths: List[Path],
        headless: bool,
        parallel: bool
    ) -> List[str]:
        """Build pytest command with options."""
        cmd = [sys.executable, "-m", "pytest"]
        
        # Add test files
        for path in script_paths:
            cmd.append(str(path))
        
        # Add pytest options
        cmd.extend([
            "-v",  # Verbose
            "--tb=short",  # Short traceback
        ])
        
        # Add HTML report
        report_path = self.reports_dir / f"pytest_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.html"
        cmd.extend([
            f"--html={report_path}",
            "--self-contained-html"
        ])
        
        # Add JSON report for parsing
        json_path = self.reports_dir / "results.json"
        cmd.extend([
            f"--json-report",
            f"--json-report-file={json_path}"
        ])
        
        # Playwright options
        # pytest-playwright uses --headed as a boolean flag.
        # Headless mode is the default when --headed is not provided.
        if not headless:
            cmd.append("--headed")
        
        # Browser selection
        cmd.append("--browser=chromium")
        
        # Parallel execution (requires pytest-xdist)
        if parallel:
            try:
                import xdist
                cmd.extend(["-n", "auto"])
            except ImportError:
                logger.warning("pytest-xdist not installed, running sequentially")
        
        return cmd

    def _parse_results(self, result: subprocess.CompletedProcess, duration: float) -> Dict[str, Any]:
        """Parse pytest execution results."""
        json_path = self.reports_dir / "results.json"
        
        test_results = {
            'total': 0,
            'passed': 0,
            'failed': 0,
            'errors': 0,
            'skipped': 0,
            'duration': duration,
            'exit_code': result.returncode,
            'tests': []
        }
        
        # Try to parse JSON report
        if json_path.exists():
            try:
                with open(json_path, 'r') as f:
                    json_data = json.load(f)
                    
                    summary = json_data.get('summary', {})
                    test_results['total'] = summary.get('total', 0)
                    test_results['passed'] = summary.get('passed', 0)
                    test_results['errors'] = summary.get('error', summary.get('errors', 0))
                    test_results['failed'] = summary.get('failed', 0) + test_results['errors']
                    test_results['skipped'] = summary.get('skipped', 0)
                    
                    # Extract individual test results
                    for test in json_data.get('tests', []):
                        outcome = test.get('outcome', 'unknown')
                        error_text = None

                        if outcome in {'failed', 'error'}:
                            # Fixture/setup crashes usually appear in setup.crash or setup.longrepr.
                            for phase in ('call', 'setup', 'teardown'):
                                phase_data = test.get(phase, {})
                                if isinstance(phase_data, dict):
                                    longrepr = phase_data.get('longrepr')
                                    if longrepr:
                                        error_text = str(longrepr)
                                        break
                                    crash = phase_data.get('crash')
                                    if isinstance(crash, dict) and crash.get('message'):
                                        error_text = crash.get('message')
                                        break

                        test_results['tests'].append({
                            'name': test.get('nodeid', ''),
                            'outcome': outcome,
                            'duration': test.get('duration', 0),
                            'error': error_text
                        })
                
                logger.info(f"Parsed JSON report: {test_results['total']} tests")
                
            except Exception as e:
                logger.warning(f"Failed to parse JSON report: {e}")
        
        # Fallback: parse stdout if JSON parsing failed
        if test_results['total'] == 0:
            stdout = result.stdout
            
            # Count test results from output
            passed_count = stdout.count(' PASSED')
            failed_count = stdout.count(' FAILED')
            error_count = stdout.count(' ERROR')
            skipped_count = stdout.count(' SKIPPED')
            
            test_results['total'] = passed_count + failed_count + error_count + skipped_count
            test_results['passed'] = passed_count
            test_results['errors'] = error_count
            test_results['failed'] = failed_count + error_count
            test_results['skipped'] = skipped_count
            
            # Try to extract test names from output
            import re
            test_pattern = r'(test_\w+\.py::\w+)\s+(PASSED|FAILED|ERROR|SKIPPED)'
            matches = re.findall(test_pattern, stdout)
            
            for test_name, outcome in matches:
                test_results['tests'].append({
                    'name': test_name,
                    'outcome': outcome.lower(),
                    'duration': 0.0,
                    'error': None
                })
            
            logger.info(f"Parsed from stdout: {test_results['total']} tests")
        
        # If still no results, log the output for debugging
        if test_results['total'] == 0 and result.returncode != 0:
            logger.error(f"Pytest failed with exit code {result.returncode}")
            logger.error(f"STDOUT:\n{result.stdout}")
            logger.error(f"STDERR:\n{result.stderr}")
        
        return test_results

    def run_single_test(self, script_path: Path) -> Dict[str, Any]:
        """Run a single test script."""
        return self.run_tests([script_path])
