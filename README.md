# EvoAgent — Evolutionary Analysis Assistant

EvoAgent is a research tool that combines PubMed literature mining with ChatGPT API-driven analysis to generate evolutionary insights for biological trait discovery. It transforms biological trait queries into structured analysis reports across four core mission areas: target identification, model selection, biologics design, and technology development. EvoAgent also allows users to limit the ChatGPT API to only use the papers retrieved from PubMed, which can be useful for ensuring that the analysis is based on peer-reviewed research.

## Mission Areas

### Target Identification
Mining billions of years of evolution to systematize target discovery by identifying causal mechanisms and evolutionary conservation patterns.

### Model Selection  
Improving research outcomes by selecting optimal research organisms based on human relevance and experimental tractability.

### Biologics Design
Designing proteins from evolutionary principles using fitness predictions and evolutionary insights.

### Technology Development
Building organism-agnostic assays and tools to test predictions and investigate biological mechanisms.

## Quick Start

### Installation

```bash
# Clone the repository
git clone <repository-url>
cd evoagent

# Create virtual environment
python3 -m venv evoagent_env
source evoagent_env/bin/activate

# Install dependencies
pip install -r requirements.txt
```

### Setup

Set your OpenAI API key:
```bash
export OPENAI_API_KEY=your_api_key_here
```

### Basic Usage Examples

### Example Biological Traits
- Longevity
- Regeneration
- Disease resistance

### Example Terminal Command
```bash
python evoagent.py "longevity" --n 12 --years 10 --open-access true --model gpt-4o-mini --literature-only
```

Explained: 
- `longevity`: The trait to analyze
- `--n 12`: Maximum papers to fetch (default: 12)
- `--years 10`: Lookback window in years (default: 12)
- `--open-access true`: Bias toward open access papers (default: false)
- `--model gpt-4o-mini`: OpenAI model to use (default: gpt-4o-mini)
- `--literature-only`: Restrict OpenAI to only use provided papers (no value needed)

## Output Files

Each analysis generates two files:

### Markdown Report (`evoagent_<trait>.md`)
Structured analysis with sections for:
- **Target Identification**: Causal mechanisms and evolutionary conservation
- **Model Selection**: Recommended organisms with human relevance rationale
- **Biologics Design**: Protein targets and evolutionary principles
- **Technology Development**: Assay opportunities and tool development
- **Supporting Information**: Key findings, research gaps, experimental priorities

### Raw Data (`evoagent_<trait>_papers.json`)
Complete paper metadata including:
- PubMed IDs, titles, abstracts
- Journal names, publication years
- DOIs and URLs

## Dependencies

- **requests**: PubMed API interactions
- **pydantic**: Data validation and modeling
- **openai**: AI analysis capabilities

## Current Limitations

- Abstract-only analysis
- Limited to PubMed
- No access to full papers or supplementary materials

### Future Work

- Full-text integration
- Multi-database support
- Patent literature integration
- Clinical trial data integration

Author: Kate Barouch

---

*EvoAgent: Mining billions of years of evolution to systematize biological discovery*