"""Export utilities for test cases."""

import json
from pathlib import Path
from typing import Union, List
from io import StringIO, BytesIO
from datetime import datetime
import csv

import pandas as pd
from loguru import logger
from openpyxl import Workbook
from openpyxl.styles import Font, Alignment, PatternFill, Border, Side

from models.test_case_schema import TestSuite, TestCase
from models.coverage_schema import CoverageMatrix, TraceabilityMatrix
from models.requirement_schema import RequirementAnalysis


class Exporter:
    """Export test cases and reports in various formats."""

    def __init__(self) -> None:
        """Initialize the exporter."""
        logger.info("Exporter initialized")

    # ========== OLD METHODS (KEPT AS-IS) ==========

    def export_to_json_file(self, test_suite: TestSuite, output_path: Union[str, Path]) -> bool:
        """
        Export test suite to JSON file.

        Args:
            test_suite: TestSuite object to export
            output_path: Path to output JSON file

        Returns:
            True if successful, False otherwise
        """
        logger.info(f"Exporting test suite to JSON: {output_path}")
        
        try:
            output_path = Path(output_path)
            output_path.parent.mkdir(parents=True, exist_ok=True)
            
            with open(output_path, 'w', encoding='utf-8') as f:
                json.dump(test_suite.model_dump(), f, indent=2, ensure_ascii=False)
            
            logger.success(f"Successfully exported to {output_path}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to export JSON: {e}")
            return False

    def export_to_csv_file(self, test_suite: TestSuite, output_path: Union[str, Path]) -> bool:
        """
        Export test suite to CSV file.

        Args:
            test_suite: TestSuite object to export
            output_path: Path to output CSV file

        Returns:
            True if successful, False otherwise
        """
        logger.info(f"Exporting test suite to CSV: {output_path}")
        
        try:
            output_path = Path(output_path)
            output_path.parent.mkdir(parents=True, exist_ok=True)
            
            test_cases_data = [tc.model_dump() for tc in test_suite.test_cases]
            df = pd.DataFrame(test_cases_data)
            
            df['test_steps'] = df['test_steps'].apply(lambda x: ' | '.join(x))
            
            df.to_csv(output_path, index=False, encoding='utf-8')
            
            logger.success(f"Successfully exported to {output_path}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to export CSV: {e}")
            return False

    # ========== NEW METHODS FOR STREAMLIT (RETURN BYTES/STRING) ==========

    def export_to_json(self, test_suite: TestSuite) -> str:
        """
        Export test suite to JSON string (for Streamlit download).

        Args:
            test_suite: TestSuite object

        Returns:
            JSON string
        """
        logger.info("Exporting test suite to JSON string")
        
        data = {
            "metadata": {
                "export_date": datetime.now().isoformat(),
                "total_test_cases": len(test_suite.test_cases),
                "coverage_percentage": test_suite.coverage_percentage,
                "total_requirements": test_suite.total_requirements,
                "covered_requirements": test_suite.covered_requirements
            },
            "test_cases": [tc.model_dump() for tc in test_suite.test_cases]
        }
        
        return json.dumps(data, indent=2, ensure_ascii=False)

    def export_to_csv(self, test_suite: TestSuite) -> str:
        """
        Export test suite to CSV string (for Streamlit download).

        Args:
            test_suite: TestSuite object

        Returns:
            CSV string
        """
        logger.info("Exporting test suite to CSV string")
        
        output = StringIO()
        writer = csv.writer(output)
        
        # Header
        writer.writerow([
            "Test ID",
            "Requirement ID",
            "Test Type",
            "Priority",
            "Preconditions",
            "Test Steps",
            "Expected Result",
            "Acceptance Criteria",
            "Coverage Reference"
        ])
        
        # Data rows
        for tc in test_suite.test_cases:
            writer.writerow([
                tc.test_id,
                tc.requirement_id,
                tc.test_type,
                tc.priority,
                tc.preconditions,
                " | ".join(tc.test_steps),
                tc.expected_result,
                tc.acceptance_criteria,
                tc.coverage_reference
            ])
        
        return output.getvalue()

    def export_coverage_matrix_excel(self, coverage_matrix: CoverageMatrix) -> bytes:
        """
        Export coverage matrix to Excel format.

        Args:
            coverage_matrix: CoverageMatrix object

        Returns:
            Excel file as bytes
        """
        logger.info("Exporting coverage matrix to Excel")
        
        wb = Workbook()
        ws = wb.active
        ws.title = "Coverage Matrix"
        
        # Styles
        header_fill = PatternFill(start_color="366092", end_color="366092", fill_type="solid")
        header_font = Font(color="FFFFFF", bold=True, size=12)
        
        full_fill = PatternFill(start_color="C6EFCE", end_color="C6EFCE", fill_type="solid")
        partial_fill = PatternFill(start_color="FFEB9C", end_color="FFEB9C", fill_type="solid")
        none_fill = PatternFill(start_color="FFC7CE", end_color="FFC7CE", fill_type="solid")
        
        border = Border(
            left=Side(style='thin'),
            right=Side(style='thin'),
            top=Side(style='thin'),
            bottom=Side(style='thin')
        )
        
        # Summary section
        ws['A1'] = "Coverage Summary"
        ws['A1'].font = Font(bold=True, size=14)
        
        summary_data = [
            ["Total Requirements", coverage_matrix.total_requirements],
            ["Covered Requirements", coverage_matrix.covered_requirements],
            ["Partially Covered", coverage_matrix.partially_covered],
            ["Uncovered Requirements", coverage_matrix.uncovered_requirements],
            ["Overall Coverage", f"{coverage_matrix.overall_coverage:.1f}%"],
            ["High-Risk Coverage", f"{coverage_matrix.high_risk_coverage_pct:.1f}%"],
        ]
        
        for idx, (label, value) in enumerate(summary_data, start=2):
            ws[f'A{idx}'] = label
            ws[f'B{idx}'] = value
            ws[f'A{idx}'].font = Font(bold=True)
        
        # Headers for detailed coverage
        header_row = 9
        headers = ["Requirement ID", "Title", "Status", "Coverage %", "Test Count", "Mapped Tests", "Gaps"]
        
        for col_idx, header in enumerate(headers, start=1):
            cell = ws.cell(row=header_row, column=col_idx)
            cell.value = header
            cell.fill = header_fill
            cell.font = header_font
            cell.alignment = Alignment(horizontal='center', vertical='center')
            cell.border = border
        
        # Data rows
        row_idx = header_row + 1
        for cov in coverage_matrix.requirement_coverage_list:
            ws.cell(row=row_idx, column=1, value=cov.requirement_id)
            ws.cell(row=row_idx, column=2, value=cov.requirement_title)
            ws.cell(row=row_idx, column=3, value=cov.status.upper())
            ws.cell(row=row_idx, column=4, value=f"{cov.coverage_percentage:.1f}%")
            ws.cell(row=row_idx, column=5, value=cov.test_count)
            ws.cell(row=row_idx, column=6, value=", ".join(cov.mapped_test_cases))
            ws.cell(row=row_idx, column=7, value=", ".join(cov.gaps) if cov.gaps else "None")
            
            # Apply status-based coloring
            if cov.status == "full":
                fill = full_fill
            elif cov.status == "partial":
                fill = partial_fill
            else:
                fill = none_fill
            
            for col_idx in range(1, 8):
                cell = ws.cell(row=row_idx, column=col_idx)
                cell.fill = fill
                cell.border = border
                cell.alignment = Alignment(vertical='center', wrap_text=True)
            
            row_idx += 1
        
        # Adjust column widths
        ws.column_dimensions['A'].width = 15
        ws.column_dimensions['B'].width = 40
        ws.column_dimensions['C'].width = 12
        ws.column_dimensions['D'].width = 12
        ws.column_dimensions['E'].width = 12
        ws.column_dimensions['F'].width = 30
        ws.column_dimensions['G'].width = 40
        
        # Save to bytes
        output = BytesIO()
        wb.save(output)
        output.seek(0)
        
        return output.getvalue()

    def export_traceability_matrix_excel(self, traceability_matrix: TraceabilityMatrix) -> bytes:
        """
        Export traceability matrix to Excel format.

        Args:
            traceability_matrix: TraceabilityMatrix object

        Returns:
            Excel file as bytes
        """
        logger.info("Exporting traceability matrix to Excel")
        
        wb = Workbook()
        ws = wb.active
        ws.title = "Traceability Matrix"
        
        # Styles
        header_fill = PatternFill(start_color="366092", end_color="366092", fill_type="solid")
        header_font = Font(color="FFFFFF", bold=True, size=12)
        border = Border(
            left=Side(style='thin'),
            right=Side(style='thin'),
            top=Side(style='thin'),
            bottom=Side(style='thin')
        )
        
        # Headers
        headers = ["Test Case ID", "Test Name", "Requirements", "Test Type", "Priority", "Risk Level"]
        for col_idx, header in enumerate(headers, start=1):
            cell = ws.cell(row=1, column=col_idx)
            cell.value = header
            cell.fill = header_fill
            cell.font = header_font
            cell.alignment = Alignment(horizontal='center', vertical='center')
            cell.border = border
        
        # Data rows
        for idx, mapping in enumerate(traceability_matrix.mappings, start=2):
            ws.cell(row=idx, column=1, value=mapping.test_case_id)
            ws.cell(row=idx, column=2, value=mapping.test_case_name)
            ws.cell(row=idx, column=3, value=", ".join(mapping.mapped_requirements))
            ws.cell(row=idx, column=4, value=mapping.test_type)
            ws.cell(row=idx, column=5, value=mapping.priority.upper())
            ws.cell(row=idx, column=6, value=mapping.risk_level.upper())
            
            for col_idx in range(1, 7):
                cell = ws.cell(row=idx, column=col_idx)
                cell.border = border
                cell.alignment = Alignment(vertical='center', wrap_text=True)
        
        # Adjust column widths
        ws.column_dimensions['A'].width = 15
        ws.column_dimensions['B'].width = 50
        ws.column_dimensions['C'].width = 30
        ws.column_dimensions['D'].width = 15
        ws.column_dimensions['E'].width = 12
        ws.column_dimensions['F'].width = 12
        
        # Save to bytes
        output = BytesIO()
        wb.save(output)
        output.seek(0)
        
        return output.getvalue()

    def export_comprehensive_report(
        self,
        test_suite: TestSuite,
        coverage_matrix: CoverageMatrix,
        traceability_matrix: TraceabilityMatrix,
        requirement_analyses: List[RequirementAnalysis]
    ) -> bytes:
        """
        Export comprehensive report with all data.

        Args:
            test_suite: TestSuite object
            coverage_matrix: CoverageMatrix object
            traceability_matrix: TraceabilityMatrix object
            requirement_analyses: List of RequirementAnalysis objects

        Returns:
            Excel file as bytes
        """
        logger.info("Exporting comprehensive report to Excel")
        
        wb = Workbook()
        
        # Sheet 1: Summary
        ws_summary = wb.active
        ws_summary.title = "Summary"
        
        ws_summary['A1'] = "Test Case Generation Report"
        ws_summary['A1'].font = Font(bold=True, size=16)
        ws_summary['A2'] = f"Generated on: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"
        
        summary_data = [
            ["Metric", "Value"],
            ["Total Test Cases", len(test_suite.test_cases)],
            ["Total Requirements", test_suite.total_requirements],
            ["Overall Coverage", f"{coverage_matrix.overall_coverage:.1f}%"],
            ["High-Risk Coverage", f"{coverage_matrix.high_risk_coverage_pct:.1f}%"],
        ]
        
        for row_idx, (label, value) in enumerate(summary_data, start=4):
            ws_summary.cell(row=row_idx, column=1, value=label)
            ws_summary.cell(row=row_idx, column=2, value=value)
            ws_summary.cell(row=row_idx, column=1).font = Font(bold=True)
        
        ws_summary.column_dimensions['A'].width = 25
        ws_summary.column_dimensions['B'].width = 20
        
        # Sheet 2: Test Cases
        ws_tests = wb.create_sheet(title="Test Cases")
        
        headers = ["Test ID", "Requirement ID", "Type", "Priority", "Preconditions", "Test Steps", "Expected Result"]
        header_fill = PatternFill(start_color="366092", end_color="366092", fill_type="solid")
        header_font = Font(color="FFFFFF", bold=True)
        
        for col_idx, header in enumerate(headers, start=1):
            cell = ws_tests.cell(row=1, column=col_idx)
            cell.value = header
            cell.fill = header_fill
            cell.font = header_font
        
        for row_idx, tc in enumerate(test_suite.test_cases, start=2):
            ws_tests.cell(row=row_idx, column=1, value=tc.test_id)
            ws_tests.cell(row=row_idx, column=2, value=tc.requirement_id)
            ws_tests.cell(row=row_idx, column=3, value=tc.test_type)
            ws_tests.cell(row=row_idx, column=4, value=tc.priority)
            ws_tests.cell(row=row_idx, column=5, value=tc.preconditions)
            ws_tests.cell(row=row_idx, column=6, value="\n".join(tc.test_steps))
            ws_tests.cell(row=row_idx, column=7, value=tc.expected_result)
        
        ws_tests.column_dimensions['A'].width = 12
        ws_tests.column_dimensions['B'].width = 15
        ws_tests.column_dimensions['C'].width = 12
        ws_tests.column_dimensions['D'].width = 10
        ws_tests.column_dimensions['E'].width = 30
        ws_tests.column_dimensions['F'].width = 50
        ws_tests.column_dimensions['G'].width = 30
        
        # Save to bytes
        output = BytesIO()
        wb.save(output)
        output.seek(0)
        
        return output.getvalue()


# ========== LEGACY FUNCTIONS (For backward compatibility) ==========

def export_to_json(test_suite: TestSuite, output_path: Union[str, Path]) -> bool:
    """Legacy function - use Exporter class instead."""
    exporter = Exporter()
    return exporter.export_to_json_file(test_suite, output_path)


def export_to_csv(test_suite: TestSuite, output_path: Union[str, Path]) -> bool:
    """Legacy function - use Exporter class instead."""
    exporter = Exporter()
    return exporter.export_to_csv_file(test_suite, output_path)