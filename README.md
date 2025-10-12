# Adverse Drug Reaction Knowledge Graph from Summaries of Product Characteristics (SmPC)

## Scrapping related

A web scraping tool that extracts medicine information and product characteristics from European Medicines Agency (EMA) data to build an adverse drug reaction knowledge graph.

### 1. Create and activate the virtual environment
```bash
conda create -n adr_env python=3.11
conda activate adr_env
```
## Project Structure

```
.
├── README.md
├── scraping_related/
│   ├── main.py          # Main scraper implementation
│   └── utils.py         # Utility functions for data processing
└── output/              # Generated output directory
    ├── pdf/             # Downloaded PDF files
    ├── html/            # Downloaded HTML files
    └── log.csv          # Processing logs
```

## Instructions



### 1. Install required packages
```bash
conda install -c conda-forge scrapy pandas openpyxl
```

### 2. Prepare your data
- Place your `Medicines-Output.xlsx` file in the project root directory from the ema website (https://www.ema.europa.eu/en/documents/report/medicines-output-medicines-report_en.xlsx)

- This file should contain medicine URLs and metadata

## Configuration

The scraper uses these default file paths (configurable in [`main.py`](scraping_related/main.py)):
- Input file: `../Medicines-Output.xlsx`
- Output directory: `output/`
- Log file: `output/log.csv`

### 3. Run the scraper
```bash
cd scraping_related
python main.py
```

