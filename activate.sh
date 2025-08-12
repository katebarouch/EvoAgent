#!/bin/bash
# EvoAgent Environment Activation Script

echo "Activating EvoAgent environment..."
source venv/bin/activate

echo "EvoAgent environment is now active!"
echo "Available commands:"
echo "  python evoagent.py                    - Run basic EvoAgent example"
echo "  python examples/basic_optimization.py - Run comprehensive examples"
echo "  jupyter notebook                      - Start Jupyter for interactive development"
echo "  deactivate                           - Exit the virtual environment"
echo ""
echo "Project structure:"
echo "  evoagent.py       - Main EvoAgent class"
echo "  examples/         - Example scripts"
echo "  requirements.txt  - Dependencies"
echo "  README.md         - Documentation"
