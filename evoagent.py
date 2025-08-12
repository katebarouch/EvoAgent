#!/usr/bin/env python3
"""
EvoAgent — Evolutionary Insight Assistant
-----------------------------------------------------------------
A ChatGPT API + PubMed tool that turns a gene/protein/phenotype query
into a structured evolutionary summary + translational ideas for therapeutics R&D.

Author: Kate Barouch
"""

import os
import sys
import time
import json
import argparse
import urllib.parse
from typing import List, Dict, Any, Optional

import requests
from pydantic import BaseModel, Field, ValidationError
from rich import print
from rich.progress import track
import xml.etree.ElementTree as ET

# --- Constants ---
PUBMED_BASE = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils"
SEMANTIC_SCHOLAR_BASE = "https://api.semanticscholar.org/graph/v1"
DEFAULT_MODEL = os.environ.get("OPENAI_MODEL", "gpt-4o-mini")
OPENAI_API_KEY = os.environ.get("OPENAI_API_KEY")

# --- Data Models ---
class Paper(BaseModel):
    pmid: str
    title: str
    journal: Optional[str] = None
    year: Optional[str] = None
    doi: Optional[str] = None
    abstract: Optional[str] = None
    url: Optional[str] = None
    citationCount: Optional[int] = None

class EvoAnalysis(BaseModel):
    biological_trait: str
    evolutionary_context: str
    
    # OpenAI returns nested structures with lowercase keys
    target_identification: Optional[Dict[str, Any]] = Field(default_factory=dict)
    model_selection: Optional[Dict[str, Any]] = Field(default_factory=dict)
    biologics_design: Optional[Dict[str, Any]] = Field(default_factory=dict)
    technology_development: Optional[Dict[str, Any]] = Field(default_factory=dict)
    supporting_information: Optional[Dict[str, Any]] = Field(default_factory=dict)
    
    # Helper properties to access nested data easily
    @property
    def causal_mechanisms(self) -> List[str]:
        return self.target_identification.get('causal_mechanisms', [])
    
    @property
    def evolutionary_conservation(self) -> List[str]:
        return self.target_identification.get('evolutionary_conservation', [])
    
    @property
    def recommended_organisms(self) -> List[Dict[str, str]]:
        return self.model_selection.get('recommended_organisms', [])
    
    @property
    def human_relevance_rationale(self) -> List[str]:
        return self.model_selection.get('human_relevance_rationale', [])
    
    @property
    def protein_targets(self) -> List[str]:
        return self.biologics_design.get('protein_targets', [])
    
    @property
    def evolutionary_principles(self) -> List[str]:
        return self.biologics_design.get('evolutionary_principles', [])
    
    @property
    def fitness_predictions(self) -> List[str]:
        return self.biologics_design.get('fitness_predictions', [])
    
    @property
    def assay_opportunities(self) -> List[str]:
        return self.technology_development.get('assay_opportunities', [])
    
    @property
    def tool_development(self) -> List[str]:
        return self.technology_development.get('tool_development', [])
    
    @property
    def organism_agnostic_approaches(self) -> List[str]:
        return self.technology_development.get('organism_agnostic_approaches', [])
    
    @property
    def key_findings(self) -> List[str]:
        return self.supporting_information.get('key_findings', [])
    
    @property
    def research_gaps(self) -> List[str]:
        return self.supporting_information.get('research_gaps', [])
    
    @property
    def experimental_priorities(self) -> List[str]:
        return self.supporting_information.get('experimental_priorities', [])
    
    @property
    def references(self) -> List[Dict[str, str]]:
        return self.supporting_information.get('references', [])


# --- PubMed helpers ---
def pubmed_search(query: str, n: int = 15, years: int = 10, open_access: bool = False) -> List[str]:
    """
    Return a list of PMIDs for the query.
    """
    current_year = int(time.strftime("%Y"))
    start_year = current_year - years
    year_filter = f'("{start_year}"[Date - Publication] : "{current_year}"[Date - Publication])'

    terms = [query, year_filter]
    if open_access:
        # Bias to open/free full text; this is imperfect but helpful.
        terms.append('"loattrfree full text"[sb]')

    term = " AND ".join(terms)
    params = {
        "db": "pubmed",
        "term": term,
        "retmode": "json",
        "retmax": str(n),
        "sort": "relevance",
    }
    resp = requests.get(f"{PUBMED_BASE}/esearch.fcgi", params=params, timeout=30)
    resp.raise_for_status()
    data = resp.json()
    pmids = data.get("esearchresult", {}).get("idlist", [])
    return pmids


def pubmed_fetch_details(pmids: List[str]) -> List[Paper]:
    """
    Fetch titles/abstracts/metadata via ESummary (fast) and EFetch (for abstracts).
    """
    if not pmids:
        return []

    # ESummary for titles, journal, year, DOI
    params = {
        "db": "pubmed",
        "id": ",".join(pmids),
        "retmode": "json",
    }
    r_sum = requests.get(f"{PUBMED_BASE}/esummary.fcgi", params=params, timeout=30)
    r_sum.raise_for_status()
    summary = r_sum.json().get("result", {})

    papers_map: Dict[str, Paper] = {}
    for pid in pmids:
        item = summary.get(pid, {})
        title = item.get("title", "") or ""
        journal = item.get("fulljournalname") or item.get("source")
        year = None
        try:
            pubdate = item.get("pubdate", "") or ""
            year = pubdate.split(" ")[0].split("-")[0]
        except Exception:
            year = None
        doi = None
        for a in item.get("articleids", []):
            if a.get("idtype") == "doi":
                doi = a.get("value")
                break
        url = f"https://pubmed.ncbi.nlm.nih.gov/{pid}/"
        papers_map[pid] = Paper(pmid=pid, title=title, journal=journal, year=year, doi=doi, url=url)

    # EFetch for abstracts (XML)
    params = {
        "db": "pubmed",
        "id": ",".join(pmids),
        "retmode": "xml",
    }
    r_fetch = requests.get(f"{PUBMED_BASE}/efetch.fcgi", params=params, timeout=60)
    r_fetch.raise_for_status()

    try:
        root = ET.fromstring(r_fetch.text)
        # XML structure: PubmedArticleSet/PubmedArticle/MedlineCitation/PMID / Article/Abstract/AbstractText
        for article in root.findall(".//PubmedArticle"):
            pmid_el = article.find(".//MedlineCitation/PMID")
            if pmid_el is None or pmid_el.text is None:
                continue
            pid = pmid_el.text.strip()
            if pid not in papers_map:
                continue
            abstract_texts = []
            for a in article.findall(".//Article/Abstract/AbstractText"):
                if a.text:
                    abstract_texts.append(a.text.strip())
            if abstract_texts:
                papers_map[pid].abstract = "\n".join(abstract_texts)
    except ET.ParseError:
        # Fall back silently if parsing fails
        print(f"Failed to parse abstract for PMID {pmid}")

    return [papers_map[p] for p in pmids if p in papers_map]

# --- OpenAI Summarization ---
def build_context_block(papers: List[Paper]) -> str:
    """
    Convert fetched papers into a context string for ChatGPT.
    """
    lines = []
    for i, p in enumerate(papers, 1):
        ref = f"[{i}] PMID:{p.pmid}"
        parts = [f"Title: {p.title}"]
        if p.journal:
            parts.append(f"Journal: {p.journal}")
        if p.year:
            parts.append(f"Year: {p.year}")
        if p.doi:
            parts.append(f"DOI: {p.doi}")
        if p.url:
            parts.append(f"URL: {p.url}")
        if p.citationCount is not None:
            parts.append(f"Citations: {p.citationCount}")
        if p.abstract:
            parts.append(f"Abstract: {p.abstract[:2000]}")  # cap per paper
        block = f"{ref}\n" + "\n".join(parts)
        lines.append(block)
    return "\n\n".join(lines)


def call_openai_structured_summary(query: str, context: str, model: str = DEFAULT_MODEL) -> EvoAnalysis:
    """
    Call OpenAI Chat Completions to produce a structured JSON summary.
    """
    if not OPENAI_API_KEY:
        raise RuntimeError("Please set OPENAI_API_KEY env var.")

    from openai import OpenAI
    client = OpenAI(api_key=OPENAI_API_KEY)

    system_prompt = (
        "You are EvoAgent, a scientific research assistant. "
        "Your mission is to mine billions of years of evolution to systematize target discovery, "
        "improve outcomes by selecting optimal research organisms, design proteins from evolutionary principles, "
        "and build organism-agnostic tools to investigate disease mechanisms. "
        "Given a biological trait and research papers, provide structured analysis for these four core areas. "
        "Cite papers by their bracket numbers [1], [2], etc. Be specific and actionable."
    )

    user_prompt = f"""
Biological Trait: {query}

Paper Context (truncated abstracts and metadata):
{context}

Task:
Analyze this biological trait through EvoAgent's four core mission areas. Return a JSON object with these keys:

- biological_trait (string): The input trait
- evolutionary_context (string): Evolutionary background and significance

# TARGET IDENTIFICATION - Mining evolution for causal bases
- target_identification (object): Summary of target identification opportunities
- causal_mechanisms (array): Specific molecular/genetic mechanisms underlying the trait
- evolutionary_conservation (array): Conservation patterns across species that suggest importance

# MODEL SELECTION - Optimal research organisms
- model_selection (object): Summary of model organism recommendations
- recommended_organisms (array of objects): {{"organism": "...", "rationale": "...", "human_relevance": "..."}}
- human_relevance_rationale (array): Why these organisms are most relevant to human biology

# BIOLOGICS DESIGN - Protein design from evolutionary principles
- biologics_design (object): Summary of protein design opportunities
- protein_targets (array): Specific proteins that could be engineered/designed
- evolutionary_principles (array): Evolutionary insights that inform design
- fitness_predictions (array): Predictions about protein fitness/function

# TECHNOLOGY DEVELOPMENT - Assays and tools
- technology_development (object): Summary of tool development opportunities
- assay_opportunities (array): New assays that could be developed
- tool_development (array): Specific tools/technologies needed
- organism_agnostic_approaches (array): Methods that work across species

# SUPPORTING INFORMATION
- key_findings (array): Most important discoveries from the literature
- research_gaps (array): Areas needing more investigation
- experimental_priorities (array): Most important experiments to conduct next
- references (array of objects): {{"ref_id": "[n]", "pmid": "...", "title": "..."}}

Focus on actionable insights for each mission area. Be specific about experimental approaches.
"""

    completion = client.chat.completions.create(
        model=model,
        temperature=0.2,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        response_format={"type": "json_object"},
    )

    content = completion.choices[0].message.content
    
    try:
        data = json.loads(content)
        print(f"DEBUG: Successfully parsed JSON with {len(data)} keys")
        print(f"DEBUG: Keys found: {list(data.keys())}")
        return EvoAnalysis(**data)
    except (json.JSONDecodeError, ValidationError) as e:
        print(f"DEBUG: Parsing error: {e}")
        # If parsing fails, wrap the raw text so the run still completes
        return EvoAnalysis(
            biological_trait=query,
            evolutionary_context="(Parse error — showing raw model output)\n" + content,
        )


# --- Literature-Only Analysis ---
def call_literature_only_analysis(query: str, papers: List[Paper], model: str = DEFAULT_MODEL) -> EvoAnalysis:
    """
    🔒 LITERATURE-ONLY MODE: Restrict OpenAI to only use provided papers
    
    Uses the same technique as the example - inject paper data directly into prompt
    with explicit boundaries and fallback instructions.
    
    Args:
        query: The biological trait being analyzed
        papers: List of Paper objects (our curated literature)
        model: OpenAI model to use for analysis
    
    Returns:
        EvoAnalysis object based ONLY on provided literature
    """
    if not OPENAI_API_KEY:
        print("[red]Error: OPENAI_API_KEY environment variable not set[/red]")
        sys.exit(1)
    
    # Build literature-only prompt with embedded paper data
    literature_sections = []
    
    for i, paper in enumerate(papers, 1):
        paper_info = f"PAPER [{i}] - PMID:{paper.pmid}\n"
        paper_info += f"Title: {paper.title}\n"
        if paper.journal and paper.year:
            paper_info += f"Journal: {paper.journal} ({paper.year})\n"
        if paper.abstract:
            paper_info += f"Abstract: {paper.abstract}\n"
        
        literature_sections.append(f"""Use the below information from scientific paper [{i}]. If the answer cannot be found in this paper, do not use it.
        Paper Information:
        \"\"\"
        {paper_info}
        \"\"\"
        """)
    
    # Combine all literature sections
    literature_context = "\n".join(literature_sections)
    
    # System prompt with strict literature-only instructions
    system_prompt = f"""You are an evolutionary biologist analyzing scientific literature. CRITICAL CONSTRAINTS:

1. ONLY use information explicitly stated in the provided papers below
2. DO NOT use any external knowledge or training data beyond these papers
3. If information cannot be found in the provided papers, write "Not found in provided literature"
4. Always cite specific papers using [1], [2], etc. for every claim
5. Every factual statement must reference a specific paper

{literature_context}

Your task: Analyze ONLY the above papers about "{query}" and provide evolutionary insights for therapeutics R&D across four mission areas:

1. TARGET IDENTIFICATION: Identify causal mechanisms and evolutionary conservation patterns
2. MODEL SELECTION: Recommend research organisms with human relevance rationale  
3. BIOLOGICS DESIGN: Suggest protein targets and evolutionary design principles
4. TECHNOLOGY DEVELOPMENT: Propose assays, tools, and organism-agnostic approaches

Return your analysis as a JSON object with this exact structure:

{{
  "biological_trait": "the trait being analyzed",
  "evolutionary_context": "brief evolutionary background ONLY from the provided papers",
  "target_identification": {{
    "summary": "brief summary based on papers",
    "causal_mechanisms": ["mechanism 1 [paper reference]", "mechanism 2 [paper reference]", ...],
    "evolutionary_conservation": ["pattern 1 [paper reference]", "pattern 2 [paper reference]", ...]
  }},
  "model_selection": {{
    "summary": "brief summary based on papers", 
    "recommended_organisms": [
      {{"organism": "species name from papers", "rationale": "why useful based on papers", "human_relevance": "relevance to humans from papers"}},
      ...
    ],
    "human_relevance_rationale": ["rationale 1 from papers", "rationale 2 from papers", ...]
  }},
  "biologics_design": {{
    "summary": "brief summary based on papers",
    "protein_targets": ["target 1 from papers", "target 2 from papers", ...],
    "evolutionary_principles": ["principle 1 from papers", "principle 2 from papers", ...],
    "fitness_predictions": ["prediction 1 based on papers", "prediction 2 based on papers", ...]
  }},
  "technology_development": {{
    "summary": "brief summary based on papers",
    "assay_opportunities": ["assay 1 from papers", "assay 2 from papers", ...],
    "tool_development": ["tool 1 from papers", "tool 2 from papers", ...],
    "organism_agnostic_approaches": ["approach 1 from papers", "approach 2 from papers", ...]
  }},
  "supporting_information": {{
    "key_findings": ["finding 1 [paper reference]", "finding 2 [paper reference]", ...],
    "research_gaps": ["gap 1 identified in papers", "gap 2 identified in papers", ...],
    "experimental_priorities": ["priority 1 from papers", "priority 2 from papers", ...],
    "references": [
      {{"ref_id": "[1]", "pmid": "paper 1 PMID", "title": "paper 1 title"}},
      {{"ref_id": "[2]", "pmid": "paper 2 PMID", "title": "paper 2 title"}},
      ...
    ]
  }}
}}

IMPORTANT: If you cannot find sufficient information in the provided papers for any section, write "Not found in provided literature" for that section."""

    # User prompt is minimal since all data is in system prompt
    user_prompt = f"""Analyze the provided papers about "{query}" and generate the evolutionary analysis JSON. Remember: ONLY use information from the papers provided above. Do not use any external knowledge."""

    # Make API call to OpenAI
    try:
        import openai
        client = openai.OpenAI(api_key=OPENAI_API_KEY)
        
        completion = client.chat.completions.create(
            model=model,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt}
            ],
            temperature=0.3,  # Lower temperature for more factual responses
            max_tokens=4000,
        )
        
        # Extract and parse the AI response
        content = completion.choices[0].message.content
        
        # Parse JSON response into structured data
        try:
            data = json.loads(content)
            print(f"DEBUG: Successfully parsed literature-only JSON with {len(data)} keys")
            return EvoAnalysis(**data)
        except (json.JSONDecodeError, ValidationError) as e:
            print(f"DEBUG: Parsing error: {e}")
            # Fallback: Return basic structure with raw content
            return EvoAnalysis(
                biological_trait=query,
                evolutionary_context="(Parse error — showing raw model output)\n" + content,
            )
            
    except Exception as e:
        print(f"[red]OpenAI API error: {e}[/red]")
        # Return basic fallback structure
        return EvoAnalysis(
            biological_trait=query,
            evolutionary_context=f"Error calling OpenAI API: {e}",
        )


# --- Formatting ---
def to_markdown(analysis: EvoAnalysis) -> str:
    def list_block(title: str, items: List[str]) -> str:
        if not items:
            return f"### {title}\n- _None_\n"
        return "### " + title + "\n" + "\n".join(f"- {it}" for it in items) + "\n"

    md = []
    md.append(f"# EvoAgent Analysis — {analysis.biological_trait}")
    md.append("Generated by EvoAgent (ChatGPT + PubMed)")
    md.append("")
    md.append("## Evolutionary Context")
    md.append(analysis.evolutionary_context or "_No context returned._")
    md.append("")
    
    # Target Identification
    md.append("## Target Identification")
    md.append("*Mining billions of years of evolution to systematize target discovery*")
    md.append("")
    md.append(list_block("Causal Mechanisms", analysis.causal_mechanisms))
    md.append(list_block("Evolutionary Conservation", analysis.evolutionary_conservation))
    md.append("")
    
    # Model Selection
    md.append("## Model Selection")
    md.append("*Improving outcomes by picking useful research organisms*")
    md.append("")
    if analysis.recommended_organisms:
        md.append("### Recommended Organisms")
        for org in analysis.recommended_organisms:
            organism = org.get('organism', 'Unknown')
            rationale = org.get('rationale', 'No rationale provided')
            relevance = org.get('human_relevance', 'No relevance noted')
            md.append(f"- **{organism}**: {rationale} (Human relevance: {relevance})")
        md.append("")
    md.append(list_block("Human Relevance Rationale", analysis.human_relevance_rationale))
    
    # Biologics Design
    md.append("## Biologics Design")
    md.append("*Designing proteins from evolutionary principles*")
    md.append("")
    md.append(list_block("Protein Targets", analysis.protein_targets))
    md.append(list_block("Evolutionary Principles", analysis.evolutionary_principles))
    md.append(list_block("Fitness Predictions", analysis.fitness_predictions))
    
    # Technology Development
    md.append("## Technology Development")
    md.append("*Building assays and tools to test our predictions*")
    md.append("")
    md.append(list_block("Assay Opportunities", analysis.assay_opportunities))
    md.append(list_block("Tool Development", analysis.tool_development))
    md.append(list_block("Organism-Agnostic Approaches", analysis.organism_agnostic_approaches))
    
    # Supporting Information
    md.append("## Supporting Information")
    md.append(list_block("Key Findings", analysis.key_findings))
    md.append(list_block("Research Gaps", analysis.research_gaps))
    md.append(list_block("Experimental Priorities", analysis.experimental_priorities))

    # References
    md.append("## References")
    if analysis.references:
        for r in analysis.references:
            rid = r.get("ref_id", "?")
            pmid = r.get("pmid", "")
            title = r.get("title", "")
            md.append(f"- {rid} PMID:{pmid} — {title}")
    else:
        md.append("- _None returned_")

    return "\n".join(md)


# --- CLI ---
def main():
    parser = argparse.ArgumentParser(description="EvoAgent — Evolutionary Analysis Platform")
    parser.add_argument("query", help="Biological trait to analyze (e.g., 'longevity', 'regeneration', 'disease resistance')")
    parser.add_argument("--n", type=int, default=12, help="Max PubMed papers to fetch (default: 12)")
    parser.add_argument("--years", type=int, default=12, help="Lookback window in years (default: 12)")
    parser.add_argument("--open-access", type=str, default="false", help="Bias to open/free full text (true/false)")
    parser.add_argument("--model", type=str, default=DEFAULT_MODEL, help="OpenAI model (default env or gpt-4o-mini)")
    parser.add_argument("--literature-only", action="store_true", help="Restrict OpenAI to only use provided papers")
    args = parser.parse_args()

    bias_open = str(args.open_access).lower() in ("true", "1", "yes")
    query = args.query.strip()

    print(f"[bold]EvoAgent[/bold] starting for query: [cyan]{query}[/cyan]")
    print(f"- Papers: up to {args.n}, Years: {args.years}, Open Access bias: {bias_open}")
    pmids = pubmed_search(query, n=args.n, years=args.years, open_access=bias_open)
    if not pmids:
        print("[yellow]No PubMed results found.[/yellow]")
        sys.exit(0)

    papers = pubmed_fetch_details(pmids)

    if args.literature_only:
        summary = call_literature_only_analysis(query, papers, model=args.model)
    else:
        context = build_context_block(papers)
        summary = call_openai_structured_summary(query, context, model=args.model)

    md = to_markdown(summary)
    safe_query = "".join(c for c in query if c.isalnum() or c in ("_", "-")).rstrip()
    out_path = f"./evoagent_{safe_query or 'query'}.md"
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(md)

    with open(f"./evoagent_{safe_query or 'query'}_papers.json", "w", encoding="utf-8") as f:
        json.dump([p.model_dump() for p in papers], f, indent=2)

    print(f"[green]Done.[/green] Wrote: {out_path}")
    print(f"Also saved: evoagent_{safe_query or 'query'}_papers.json")


if __name__ == "__main__":
    main()
