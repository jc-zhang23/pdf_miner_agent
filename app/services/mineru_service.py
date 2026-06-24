import os
import subprocess
import shutil
import json
from pathlib import Path

class MinerUService:
    def __init__(self, output_dir: str = "./data/output"):
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        
    def parse_pdf(self, pdf_path: str) -> dict:
        """
        Runs MinerU (magic-pdf) to extract content from the given PDF.
        """
        output_name = Path(pdf_path).stem
        current_out_dir = self.output_dir / output_name
        
        # mineru command line
        cmd = [
            "mineru",
            "-p", str(pdf_path),
            "-o", str(self.output_dir)
        ]
        
        # Execute MinerU parsing
        try:
            result = subprocess.run(cmd, check=True)
            print(f"MinerU execution successful: {result.stdout}")
        except subprocess.CalledProcessError as e:
            print(f"Error parsing PDF with MinerU: {e.stderr}")
            raise RuntimeError(f"Failed to parse PDF: {pdf_path}")
            
        # The output inside the output directory includes a middle.json or model.json or content_list.json
        # As well as the markdown file.
        # We need to find the layout output json and the markdown.
        parsed_data = self._read_parsed_data(current_out_dir)
        return parsed_data
        
    def _read_parsed_data(self, out_dir: Path) -> dict:
        """
        Reads MinerU output files to return structured content.
        Typically MinerU produces a markdown file and an images/ folder.
        """
        # Find the .md file
        md_files = list(out_dir.glob("**/*.md"))
        md_content = ""
        if md_files:
            with open(md_files[0], 'r', encoding='utf-8') as f:
                md_content = f.read()
                
        # Find json content for structured data (e.g., middle.json)
        json_data = {}
        json_files = list(out_dir.glob("**/*_content_list.json"))
        if json_files:
            with open(json_files[0], 'r', encoding='utf-8') as f:
                json_data = json.load(f)
                
        return {
            "markdown": md_content,
            "structured_json": json_data
        }

