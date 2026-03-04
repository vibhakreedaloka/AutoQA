import os
import json
import shutil
import warnings
import pandas as pd
import xml.etree.ElementTree as ET
import yaml
from typing import TypedDict, List
from pydantic import BaseModel, Field
from langgraph.graph import StateGraph, END
from langchain_openai import ChatOpenAI
from langchain_core.messages import HumanMessage
from dotenv import load_dotenv

load_dotenv()
warnings.filterwarnings("ignore")

# ─── Load Prompts from YAML ────────────────────────────────────────────────────

def load_prompt(filename: str) -> dict:
    """Load a prompt YAML file from the prompts/ directory."""
    path = os.path.join("prompts", filename)
    with open(path, "r") as f:
        return yaml.safe_load(f)

PROMPTS = {
    "test_scenarios":        load_prompt("test_scenarios.yml"),
    "test_cases":            load_prompt("test_cases.yml"),
    "feature_files":         load_prompt("feature_files.yml"),
    "page_objects":          load_prompt("page_objects.yml"),
    "step_definitions":      load_prompt("step_definitions.yml"),
    "page_objects_with_dom": load_prompt("page_objects_with_dom.yml"),
}

def fill_prompt(template: str, **kwargs) -> str:
    """Safely replace only known placeholders, leaving others like {username} untouched."""
    for key, value in kwargs.items():
        template = template.replace("{" + key + "}", value)
    return template

# ─── Pydantic Models ───────────────────────────────────────────────────────────

from typing import Optional

class TestScenario(BaseModel):
    test_scenario_id: str = Field(description="Unique ID, e.g. TS-001")
    test_scenario_description: str = Field(description="Clear description of what is being tested")
    module: str = Field(description="Module or feature area this belongs to")
    priority: str = Field(description="Critical, High, Medium, or Low")
    preconditions: Optional[str] = Field(default="", description="System state required before execution")
    test_steps_summary: Optional[str] = Field(default="", description="High-level steps summary")
    expected_result: Optional[str] = Field(default="", description="Specific measurable outcome")
    test_type: Optional[str] = Field(default="", description="Functional, Negative, Boundary, Security, etc.")
    priority_justification: Optional[str] = Field(default="", description="Rationale for priority")
    risk_area: Optional[str] = Field(default="", description="What fails if this scenario fails")
    automation_feasibility: Optional[str] = Field(default="", description="High, Medium, or Low")
    tags: Optional[List[str]] = Field(default_factory=list, description="Tags like regression, smoke, edge-case")

class TestScenarios(BaseModel):
    test_scenarios: List[TestScenario] = Field(description="List of generated test scenarios")
    analysis_summary: Optional[str] = Field(default="", description="Summary of requirement analysis")
    total_scenarios: Optional[int] = Field(default=0, description="Total number of scenarios")
    requirement_gaps: Optional[List[str]] = Field(default_factory=list, description="Ambiguities found in the requirement")

class TestCase(BaseModel):
    test_case_id: str = Field(description="Unique ID, e.g. TC-001")
    test_scenario: str = Field(description="Parent scenario ID, e.g. TS-001")
    test_steps: str = Field(description="Step-by-step instructions as a string")
    test_data: str = Field(description="Input data or preconditions as a string")
    expected_result: str = Field(description="Final measurable pass criterion")
    priority: str = Field(description="Critical, High, Medium, or Low")
    test_scenario_id: Optional[str] = Field(default="", description="Parent scenario ID (alternate field)")
    test_case_title: Optional[str] = Field(default="", description="Short action-oriented title")
    objective: Optional[str] = Field(default="", description="What this test case proves")
    test_data_summary: Optional[str] = Field(default="", description="String summary of test data used")
    test_type: Optional[str] = Field(default="", description="Functional, Negative, Boundary, etc.")
    execution_type: Optional[str] = Field(default="", description="Manual, Automated, or Both")
    estimated_execution_time: Optional[str] = Field(default="", description="e.g. 5 minutes")
    tags: Optional[List[str]] = Field(default_factory=list, description="Tags like smoke, regression")
    notes: Optional[str] = Field(default="", description="Special instructions or known issues")
    negative_assertions: Optional[List[str]] = Field(default_factory=list, description="Things that must NOT happen")
    postconditions: Optional[str] = Field(default="", description="System state after test execution")

class TestCases(BaseModel):
    test_cases: List[TestCase] = Field(description="List of generated test cases")
    defect_risk_areas: Optional[List[str]] = Field(default_factory=list, description="High-risk areas")

class FeatureFile(BaseModel):
    feature_name: Optional[str] = Field(default="", description="Name of the feature")
    module: str = Field(description="The module this feature belongs to")
    filename: Optional[str] = Field(default="", description="Filename e.g. login.feature")
    content: Optional[str] = Field(default="", description="Full Gherkin .feature file content")
    feature_file_content: Optional[str] = Field(default="", description="Full Gherkin .feature file content (alternate)")
    total_scenarios_generated: Optional[int] = Field(default=0, description="Number of scenarios generated")
    scenarios_covered: Optional[List[str]] = Field(default_factory=list, description="Scenario IDs covered")

class FeatureFiles(BaseModel):
    features: List[FeatureFile] = Field(description="List of generated feature files, one per module")

class PageObjectClass(BaseModel):
    page_name: Optional[str] = Field(default="", description="Page class name, e.g. LoginPage")
    filename: str = Field(description="Python filename, e.g. login_page.py")
    content: Optional[str] = Field(default="", description="Full Python POM class content")
    file_content: Optional[str] = Field(default="", description="Full Python POM class content (alternate)")
    class_name: Optional[str] = Field(default="", description="Class name e.g. LoginPage")
    module: Optional[str] = Field(default="", description="Module this page belongs to")
    page_url: Optional[str] = Field(default="", description="URL of this page")
    inherits_from: Optional[str] = Field(default="BasePage", description="Parent class")
    elements_defined: Optional[List[str]] = Field(default_factory=list, description="List of element attribute names")
    methods_defined: Optional[List[str]] = Field(default_factory=list, description="List of method names")
    confidence: Optional[str] = Field(default="high", description="high, medium, or low confidence")
    confidence_reason: Optional[str] = Field(default="", description="Reason if not high confidence")

class PageObjects(BaseModel):
    pom_files: Optional[List[PageObjectClass]] = Field(default_factory=list, description="List of POM class files")
    pages: Optional[List[PageObjectClass]] = Field(default_factory=list, description="List of page objects (alternate field)")
    pages_needing_dom: Optional[List[str]] = Field(default_factory=list, description="List of page URLs needing DOM extraction")

class StepDefinition(BaseModel):
    feature_name: Optional[str] = Field(default="", description="Feature name this step file covers")
    filename: str = Field(description="Python filename, e.g. login_steps.py")
    content: Optional[str] = Field(default="", description="Full Behave step definitions content")
    file_content: Optional[str] = Field(default="", description="Full step definitions content (alternate)")

class StepDefinitions(BaseModel):
    steps: List[StepDefinition] = Field(description="List of step definition files")

# ─── Agent State ───────────────────────────────────────────────────────────────

class AgentState(TypedDict):
    requirement_content: str
    test_scenarios: List[dict]
    test_cases: List[dict]
    feature_files: List[dict]
    website_url: str
    dom_files: List[dict]
    page_objects: List[dict]
    step_definitions: List[dict]
    pages_needing_dom: List[str]
    dom_extracted: bool
    error: str

# ─── Config ────────────────────────────────────────────────────────────────────

REQUIREMENT_FILE_PATH = "requirements.txt"
OUTPUT_JSON_PATH = "testscenarios/test_scenarios.json"
OUTPUT_EXCEL_PATH = "testscenarios/test_scenarios.xlsx"
TC_OUTPUT_JSON_PATH = "testcases/test_cases.json"
TC_OUTPUT_EXCEL_PATH = "testcases/test_cases.xlsx"
FF_OUTPUT_JSON_PATH = "feature_files.json"
FF_OUTPUT_DIR = "features"
TS_OUTPUT_DIR = "test_scripts"
TS_PAGES_DIR = "test_scripts/pages"
TS_STEPS_DIR = "test_scripts/steps"
TS_DOM_DIR = "test_scripts/Dom"
TS_FEATURES_DIR = "test_scripts/features"

# ─── LLM Setup ─────────────────────────────────────────────────────────────────

# Standard LLM — for scenarios, test cases, feature files
llm = ChatOpenAI(
    model="openai/gpt-4o",
    temperature=0,
    max_tokens=8000,
    openai_api_key=os.getenv("OPENROUTER_API_KEY"),
    openai_api_base="https://openrouter.ai/api/v1"
)

# Large-output LLM — for POM classes and step definitions (code-heavy, long outputs)
llm_large = ChatOpenAI(
    model="openai/gpt-4o",
    temperature=0,
    max_tokens=16000,
    openai_api_key=os.getenv("OPENROUTER_API_KEY"),
    openai_api_base="https://openrouter.ai/api/v1"
)

structured_llm    = llm.with_structured_output(TestScenarios)
structured_llm_tc = llm.with_structured_output(TestCases)
structured_llm_ff = llm.with_structured_output(FeatureFiles)
structured_llm_po = llm_large.with_structured_output(PageObjects)
structured_llm_sd = llm_large.with_structured_output(StepDefinitions)

# ─── Test Scenarios Agent Nodes ────────────────────────────────────────────────

def read_requirement_file(state: AgentState) -> AgentState:
    """Read the requirement file from the configured path."""
    try:
        with open(REQUIREMENT_FILE_PATH, "r") as f:
            content = f.read()
        return {**state, "requirement_content": content, "error": ""}
    except FileNotFoundError:
        return {**state, "error": f"File not found: {REQUIREMENT_FILE_PATH}"}


def generate_test_scenarios(state: AgentState) -> AgentState:
    """Send requirement content to LLM and generate test scenarios."""
    if state.get("error"):
        return state

    prompt = fill_prompt(PROMPTS["test_scenarios"]["test_scenarios_prompt"],
        requirement_content=state["requirement_content"]
    )

    result: TestScenarios = structured_llm.invoke([HumanMessage(content=prompt)])
    return {**state, "test_scenarios": [s.model_dump() for s in result.test_scenarios]}


def save_results(state: AgentState) -> AgentState:
    """Save test scenarios to JSON and Excel files."""
    if state.get("error"):
        return state

    scenarios = state["test_scenarios"]

    os.makedirs("testscenarios", exist_ok=True)
    with open(OUTPUT_JSON_PATH, "w") as f:
        json.dump({"test_scenarios": scenarios}, f, indent=2)
    print(f"\n📄 JSON saved: {OUTPUT_JSON_PATH}")

    df = pd.DataFrame(scenarios)
    df.to_excel(OUTPUT_EXCEL_PATH, index=False)
    print(f"📊 Excel saved: {OUTPUT_EXCEL_PATH}")

    return state


def display_results(state: AgentState) -> AgentState:
    """Print the generated test scenarios."""
    if state.get("error"):
        print(f"\n❌ Error: {state['error']}")
        return state

    print("\n✅ Generated Test Scenarios:\n")
    print(f"{'ID':<12} {'Module':<20} {'Priority':<10} {'Description'}")
    print("-" * 80)
    for scenario in state["test_scenarios"]:
        print(f"{scenario['test_scenario_id']:<12} {scenario['module']:<20} {scenario['priority']:<10} {scenario['test_scenario_description']}")

    return state

# ─── Test Cases Agent Nodes ────────────────────────────────────────────────────

def generate_test_cases(state: AgentState) -> AgentState:
    """Generate test cases from the test scenarios JSON."""
    if state.get("error"):
        return state

    try:
        with open(OUTPUT_JSON_PATH, "r") as f:
            scenarios_data = json.load(f)
    except FileNotFoundError:
        return {**state, "error": f"Test scenarios JSON not found: {OUTPUT_JSON_PATH}"}

    prompt = fill_prompt(PROMPTS["test_cases"]["test_cases_prompt"],
        scenarios_data=json.dumps(scenarios_data, indent=2)
    )

    result: TestCases = structured_llm_tc.invoke([HumanMessage(content=prompt)])
    return {**state, "test_cases": [c.model_dump() for c in result.test_cases]}


def save_test_cases(state: AgentState) -> AgentState:
    """Save test cases to JSON and Excel files."""
    if state.get("error"):
        return state

    cases = state["test_cases"]

    os.makedirs("testcases", exist_ok=True)
    with open(TC_OUTPUT_JSON_PATH, "w") as f:
        json.dump({"test_cases": cases}, f, indent=2)
    print(f"\n📄 JSON saved: {TC_OUTPUT_JSON_PATH}")

    df = pd.DataFrame(cases)
    df.to_excel(TC_OUTPUT_EXCEL_PATH, index=False)
    print(f"📊 Excel saved: {TC_OUTPUT_EXCEL_PATH}")

    return state


def display_test_cases(state: AgentState) -> AgentState:
    """Print the generated test cases."""
    if state.get("error"):
        print(f"\n❌ Error: {state['error']}")
        return state

    print("\n✅ Generated Test Cases:\n")
    print(f"{'TC ID':<12} {'Scenario':<12} {'Priority':<10} {'Expected Result'}")
    print("-" * 80)
    for case in state["test_cases"]:
        print(f"{case['test_case_id']:<12} {case['test_scenario']:<12} {case['priority']:<10} {case['expected_result'][:50]}")

    return state

# ─── Feature File Generation Agent Nodes ──────────────────────────────────────

def generate_feature_files(state: AgentState) -> AgentState:
    """Generate Behave .feature files from test cases JSON."""
    if state.get("error"):
        return state

    try:
        with open(TC_OUTPUT_JSON_PATH, "r") as f:
            test_cases_data = json.load(f)
        with open(OUTPUT_JSON_PATH, "r") as f:
            scenarios_data = json.load(f)
    except FileNotFoundError as e:
        return {**state, "error": f"Required JSON not found: {e}"}

    prompt = fill_prompt(PROMPTS["feature_files"]["feature_files_prompt"],
        scenarios_data=json.dumps(scenarios_data, indent=2),
        test_cases_data=json.dumps(test_cases_data, indent=2)
    )

    result: FeatureFiles = structured_llm_ff.invoke([HumanMessage(content=prompt)])
    return {**state, "feature_files": [f.model_dump() for f in result.features]}


def save_feature_files(state: AgentState) -> AgentState:
    """Save feature files as .feature files and JSON."""
    if state.get("error"):
        return state

    features = state["feature_files"]

    os.makedirs(FF_OUTPUT_DIR, exist_ok=True)

    for feature in features:
        filename = feature["module"].lower().replace(" ", "_") + ".feature"
        filepath = os.path.join(FF_OUTPUT_DIR, filename)
        gherkin = feature.get("feature_file_content") or feature.get("content", "")
        with open(filepath, "w") as f:
            f.write(gherkin)
        print(f"🥒 Feature file saved: {filepath}")

    with open(FF_OUTPUT_JSON_PATH, "w") as f:
        json.dump({"feature_files": features}, f, indent=2)
    print(f"\n📄 JSON saved: {FF_OUTPUT_JSON_PATH}")

    return state


def display_feature_files(state: AgentState) -> AgentState:
    """Print the generated feature files summary."""
    if state.get("error"):
        print(f"\n❌ Error: {state['error']}")
        return state

    print("\n✅ Generated Feature Files:\n")
    print(f"{'Module':<25} {'Feature Name'}")
    print("-" * 60)
    for feature in state["feature_files"]:
        print(f"{feature['module']:<25} {feature['feature_name']}")

    return state

# ─── Test Script Generator Agent Nodes ────────────────────────────────────────

def get_website_url(state: AgentState) -> AgentState:
    """Get the website URL from the user."""
    url = input("\n🌐 Enter the website URL to test (e.g. https://example.com): ").strip()
    return {**state, "website_url": url}


def generate_test_scripts(state: AgentState) -> AgentState:
    """Generate Page Object classes and step definitions without DOM."""
    if state.get("error"):
        return state

    try:
        with open(FF_OUTPUT_JSON_PATH, "r") as f:
            feature_data = json.load(f)
        with open(TC_OUTPUT_JSON_PATH, "r") as f:
            test_cases_data = json.load(f)
    except FileNotFoundError as e:
        return {**state, "error": f"Required JSON not found: {e}"}

    website_url = state.get("website_url", "")

    # ── Generate Page Object classes ──
    # Trim feature data to reduce prompt size: only send module, feature_name, content
    feature_summary = [{"module": f.get("module"), "feature_name": f.get("feature_name"), "content": f.get("feature_file_content") or f.get("content","")} for f in feature_data.get("feature_files", [])]
    # Trim test cases to reduce prompt size: only core fields needed for POM generation
    tc_summary = [{"test_case_id": t.get("test_case_id"), "test_scenario": t.get("test_scenario"), "test_steps": t.get("test_steps","")[:300], "expected_result": t.get("expected_result","")[:200]} for t in test_cases_data.get("test_cases", [])]

    po_prompt = fill_prompt(PROMPTS["page_objects"]["page_objects_prompt"],
        website_url=website_url,
        feature_data=json.dumps(feature_summary, indent=2),
        test_cases_data=json.dumps(tc_summary, indent=2)
    )

    po_result: PageObjects = structured_llm_po.invoke([HumanMessage(content=po_prompt)])
    all_pages = po_result.pom_files or po_result.pages or []

    # For step defs: send only filenames + methods to keep prompt small
    pages_summary = [{"filename": p.filename, "class_name": p.class_name or p.page_name, "methods_defined": p.methods_defined} for p in all_pages]

    # ── Generate Step Definitions ──
    sd_prompt = fill_prompt(PROMPTS["step_definitions"]["step_definitions_prompt"],
        website_url=website_url,
        feature_data=json.dumps(feature_summary, indent=2),
        test_cases_data=json.dumps(tc_summary, indent=2),
        page_objects=json.dumps(pages_summary, indent=2)
    )

    sd_result: StepDefinitions = structured_llm_sd.invoke([HumanMessage(content=sd_prompt)])

    return {
        **state,
        "page_objects": [p.model_dump() for p in all_pages],
        "step_definitions": [s.model_dump() for s in sd_result.steps],
        "pages_needing_dom": po_result.pages_needing_dom or [],
    }


def extract_page_dom(state: AgentState) -> AgentState:
    """PageDOM Agent: Use Playwright to extract interactive DOM and save as XML."""
    if state.get("error"):
        return state

    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        return {**state, "error": "Playwright not installed. Run: pip install playwright && playwright install"}

    os.makedirs(TS_DOM_DIR, exist_ok=True)
    pages_needing_dom = state.get("pages_needing_dom", [])
    dom_files = []

    print(f"\n🔍 PageDOM Agent: Extracting DOM for {len(pages_needing_dom)} page(s)...")

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)

        for url in pages_needing_dom:
            try:
                print(f"   → Visiting: {url}")
                page = browser.new_page()
                page.goto(url, wait_until="networkidle", timeout=30000)

                elements = page.evaluate("""
                    () => {
                        const selectors = 'input, button, a, select, textarea, form, [role="button"], [role="link"], [role="checkbox"], [role="radio"], [role="textbox"], [role="combobox"], [data-testid], [aria-label], [onclick]';
                        const els = document.querySelectorAll(selectors);
                        return Array.from(els).map(el => ({
                            tag: el.tagName.toLowerCase(),
                            id: el.id || '',
                            name: el.getAttribute('name') || '',
                            type: el.getAttribute('type') || '',
                            text: el.textContent.trim().substring(0, 100),
                            placeholder: el.getAttribute('placeholder') || '',
                            className: el.className || '',
                            href: el.getAttribute('href') || '',
                            role: el.getAttribute('role') || '',
                            aria_label: el.getAttribute('aria-label') || '',
                            data_testid: el.getAttribute('data-testid') || '',
                            value: el.value || ''
                        }));
                    }
                """)
                page.close()

                page_name = url.replace("https://", "").replace("http://", "").replace("/", "_").replace(".", "_")
                root = ET.Element("InteractiveDOM", url=url, page=page_name)
                for el in elements:
                    elem = ET.SubElement(root, "element")
                    for key, value in el.items():
                        if value:
                            elem.set(key, str(value))

                xml_content = ET.tostring(root, encoding="unicode")
                xml_path = os.path.join(TS_DOM_DIR, f"{page_name}.xml")

                with open(xml_path, "w", encoding="utf-8") as f:
                    f.write('<?xml version="1.0" encoding="UTF-8"?>\n')
                    f.write(xml_content)

                print(f"   ✅ DOM saved: {xml_path} ({len(elements)} elements)")
                dom_files.append({"page_name": page_name, "url": url, "xml_path": xml_path, "content": xml_content})

            except Exception as e:
                print(f"   ⚠️  Could not extract DOM for {url}: {e}")

        browser.close()

    return {**state, "dom_files": dom_files, "dom_extracted": True}


def generate_test_scripts_with_dom(state: AgentState) -> AgentState:
    """Regenerate Page Object classes using the extracted DOM for accurate locators."""
    if state.get("error"):
        return state

    dom_files = state.get("dom_files", [])
    if not dom_files:
        return state

    try:
        with open(FF_OUTPUT_JSON_PATH, "r") as f:
            feature_data = json.load(f)
        with open(TC_OUTPUT_JSON_PATH, "r") as f:
            test_cases_data = json.load(f)
    except FileNotFoundError as e:
        return {**state, "error": f"Required JSON not found: {e}"}

    website_url = state.get("website_url", "")

    dom_context = ""
    for dom in dom_files:
        dom_context += f"\n\n--- DOM for {dom['url']} ---\n{dom['content']}"

    # ── Regenerate Page Objects with DOM ──
    feature_summary = [{"module": f.get("module"), "feature_name": f.get("feature_name"), "content": f.get("feature_file_content") or f.get("content","")} for f in feature_data.get("feature_files", [])]
    tc_summary = [{"test_case_id": t.get("test_case_id"), "test_scenario": t.get("test_scenario"), "test_steps": t.get("test_steps","")[:300], "expected_result": t.get("expected_result","")[:200]} for t in test_cases_data.get("test_cases", [])]

    po_prompt = fill_prompt(PROMPTS["page_objects_with_dom"]["page_objects_with_dom_prompt"],
        website_url=website_url,
        feature_data=json.dumps(feature_summary, indent=2),
        test_cases_data=json.dumps(tc_summary, indent=2),
        dom_context=dom_context
    )

    po_result: PageObjects = structured_llm_po.invoke([HumanMessage(content=po_prompt)])
    all_pages = po_result.pom_files or po_result.pages or []

    pages_summary = [{"filename": p.filename, "class_name": p.class_name or p.page_name, "methods_defined": p.methods_defined} for p in all_pages]

    # ── Regenerate Step Definitions ──
    sd_prompt = fill_prompt(PROMPTS["step_definitions"]["step_definitions_prompt"],
        website_url=website_url,
        feature_data=json.dumps(feature_summary, indent=2),
        test_cases_data=json.dumps(tc_summary, indent=2),
        page_objects=json.dumps(pages_summary, indent=2)
    )

    sd_result: StepDefinitions = structured_llm_sd.invoke([HumanMessage(content=sd_prompt)])

    return {
        **state,
        "page_objects": [p.model_dump() for p in all_pages],
        "step_definitions": [s.model_dump() for s in sd_result.steps],
        "pages_needing_dom": [],
    }


def save_test_scripts(state: AgentState) -> AgentState:
    """Save all test script files into the test_scripts folder."""
    if state.get("error"):
        return state

    for folder in [TS_PAGES_DIR, TS_STEPS_DIR, TS_DOM_DIR, TS_FEATURES_DIR]:
        os.makedirs(folder, exist_ok=True)

    for page in state.get("page_objects", []):
        filepath = os.path.join(TS_PAGES_DIR, page["filename"])
        page_content = page.get("file_content") or page.get("content", "")
        with open(filepath, "w") as f:
            f.write(page_content)
        print(f"📝 Page Object saved: {filepath}")

    init_path = os.path.join(TS_PAGES_DIR, "__init__.py")
    with open(init_path, "w") as f:
        f.write("# Page Object Models\n")

    for step in state.get("step_definitions", []):
        filepath = os.path.join(TS_STEPS_DIR, step["filename"])
        step_content = step.get("file_content") or step.get("content", "")
        with open(filepath, "w") as f:
            f.write(step_content)
        print(f"📝 Step Definition saved: {filepath}")

    if os.path.exists(FF_OUTPUT_DIR):
        for fname in os.listdir(FF_OUTPUT_DIR):
            if fname.endswith(".feature"):
                shutil.copy(
                    os.path.join(FF_OUTPUT_DIR, fname),
                    os.path.join(TS_FEATURES_DIR, fname)
                )
                print(f"🥒 Feature copied: test_scripts/features/{fname}")

    env_content = f"""from playwright.sync_api import sync_playwright


def before_all(context):
    context.playwright = sync_playwright().start()
    context.browser = context.playwright.chromium.launch(headless=False)
    context.base_url = "{state.get('website_url', '')}"


def before_scenario(context, scenario):
    context.page = context.browser.new_page()
    context.page.set_default_timeout(30000)


def after_scenario(context, scenario):
    context.page.close()


def after_all(context):
    context.browser.close()
    context.playwright.stop()
"""
    env_path = os.path.join(TS_OUTPUT_DIR, "environment.py")
    with open(env_path, "w") as f:
        f.write(env_content)
    print(f"⚙️  environment.py saved: {env_path}")

    print(f"\n✅ All test scripts saved in: {TS_OUTPUT_DIR}/")
    return state


def display_test_scripts(state: AgentState) -> AgentState:
    """Print the generated test scripts summary."""
    if state.get("error"):
        print(f"\n❌ Error: {state['error']}")
        return state

    print("\n✅ Generated Test Scripts:\n")
    print(f"{'Type':<20} {'File'}")
    print("-" * 60)
    for page in state.get("page_objects", []):
        print(f"{'Page Object':<20} test_scripts/pages/{page['filename']}")
    for step in state.get("step_definitions", []):
        print(f"{'Step Definition':<20} test_scripts/steps/{step['filename']}")
    print(f"{'Environment':<20} test_scripts/environment.py")
    if state.get("dom_files"):
        for dom in state["dom_files"]:
            print(f"{'DOM XML':<20} {dom['xml_path']}")

    return state

# ─── Routing ───────────────────────────────────────────────────────────────────

def route_after_generate_scripts(state: AgentState) -> str:
    """Route to PageDOM agent if locators are missing, else save scripts."""
    if state.get("pages_needing_dom") and not state.get("dom_extracted"):
        return "extract_page_dom"
    return "save_test_scripts"

# ─── Graph ─────────────────────────────────────────────────────────────────────

def build_graph():
    graph = StateGraph(AgentState)

    # Test Scenarios Agent nodes
    graph.add_node("read_requirement_file", read_requirement_file)
    graph.add_node("generate_test_scenarios", generate_test_scenarios)
    graph.add_node("save_results", save_results)
    graph.add_node("display_results", display_results)

    # Test Cases Agent nodes
    graph.add_node("generate_test_cases", generate_test_cases)
    graph.add_node("save_test_cases", save_test_cases)
    graph.add_node("display_test_cases", display_test_cases)

    # Feature File Generation Agent nodes
    graph.add_node("generate_feature_files", generate_feature_files)
    graph.add_node("save_feature_files", save_feature_files)
    graph.add_node("display_feature_files", display_feature_files)

    # Test Script Generator Agent nodes
    graph.add_node("get_website_url", get_website_url)
    graph.add_node("generate_test_scripts", generate_test_scripts)
    graph.add_node("extract_page_dom", extract_page_dom)
    graph.add_node("generate_test_scripts_with_dom", generate_test_scripts_with_dom)
    graph.add_node("save_test_scripts", save_test_scripts)
    graph.add_node("display_test_scripts", display_test_scripts)

    graph.set_entry_point("read_requirement_file")
    graph.add_edge("read_requirement_file", "generate_test_scenarios")
    graph.add_edge("generate_test_scenarios", "save_results")
    graph.add_edge("save_results", "display_results")
    graph.add_edge("display_results", "generate_test_cases")
    graph.add_edge("generate_test_cases", "save_test_cases")
    graph.add_edge("save_test_cases", "display_test_cases")
    graph.add_edge("display_test_cases", "generate_feature_files")
    graph.add_edge("generate_feature_files", "save_feature_files")
    graph.add_edge("save_feature_files", "display_feature_files")
    graph.add_edge("display_feature_files", "get_website_url")
    graph.add_edge("get_website_url", "generate_test_scripts")

    graph.add_conditional_edges(
        "generate_test_scripts",
        route_after_generate_scripts,
        {
            "extract_page_dom": "extract_page_dom",
            "save_test_scripts": "save_test_scripts"
        }
    )

    graph.add_edge("extract_page_dom", "generate_test_scripts_with_dom")
    graph.add_edge("generate_test_scripts_with_dom", "save_test_scripts")
    graph.add_edge("save_test_scripts", "display_test_scripts")
    graph.add_edge("display_test_scripts", END)

    return graph.compile()

# ─── Main ──────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    agent = build_graph()

    initial_state: AgentState = {
        "requirement_content": "",
        "test_scenarios": [],
        "test_cases": [],
        "feature_files": [],
        "website_url": "",
        "dom_files": [],
        "page_objects": [],
        "step_definitions": [],
        "pages_needing_dom": [],
        "dom_extracted": False,
        "error": ""
    }

    agent.invoke(initial_state)
