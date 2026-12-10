import csv
import json
import os
import tkinter as tk
from pathlib import Path
from tkinter import filedialog
from dotenv import load_dotenv
from google import genai
from google.genai import types
from pydantic import BaseModel, Field

load_dotenv()  # Loads .env into os.environ
client = genai.Client()


# --- 1. Define the Exact Website Form Schema ---
class ExtinguisherItem(BaseModel):
    id_int: str = Field(description="Internal ID, e.g. EXT-03")
    serial_number: str = Field(description="New/current serial number, e.g. SN-9981204")
    brand_model: str = Field(description="Brand and model, e.g. Kidde / K6ABC")
    extinguishing_agent: str = Field(description="Agent type, e.g. Pó Químico ABC or CO2")
    capacity: str = Field(description="Capacity with unit, e.g. 6 kg")
    manufacture_year: str = Field(description="Year of manufacture, e.g. 2026")
    building_location: str = Field(description="Location inside building")
    operation_performed: str = Field(description="Operation code/description, e.g. S (Novo)")
    next_maintenance: str = Field(description="Next maintenance date MM/YYYY, e.g. 12/2027")
    replaced_equipment: str = Field(default="", description="Removed serial number and year if replaced")
    replacement_reason: str = Field(default="", description="Reason for removal/replacement if applicable")
    status_notes: str = Field(default="", description="Status or observations")


class MaintenanceReport(BaseModel):
    report_number: str = Field(description="Relatório N.º, e.g. 2026/0842")
    intervention_date: str = Field(description="Data da Intervenção, DD/MM/YYYY")
    service_type: str = Field(description="Tipo de Serviço, e.g. Substituição")
    standard_legislation: str = Field(description="Norma / Legislação applicable")

    # Executing Entity (Entidade Executante)
    executor_company: str
    executor_nif: str
    executor_address: str
    anepc_registration: str
    executor_contact: str
    np4413_certificate: str

    # Client & Site (Cliente e Local)
    client_name: str
    client_nif: str
    installation_address: str
    utilization_type_risk_cat: str
    safety_officer: str = Field(description="Responsável de Segurança (RS)")
    purchase_order_contact: str

    # Sign-off & Traceability
    technician_name: str
    technician_certificate: str
    technician_sign_date: str
    client_sign_date: str
    transport_guide_ce: str = Field(default="")
    compliant_units_total: str = Field(default="")
    technical_notes: str = Field(default="")

    # Equipment Rows
    extinguishers: list[ExtinguisherItem]


def select_pdf_file() -> Path | None:
    """Open a native file dialog so the user can select a PDF."""
    root = tk.Tk()
    root.withdraw()
    root.attributes("-topmost", True)

    file_path = filedialog.askopenfilename(
        title="Select a PDF file",
        filetypes=[("PDF files", "*.pdf"), ("All files", "*.*")],
    )
    root.destroy()

    return Path(file_path) if file_path else None


def extract_report_data(pdf_path: Path) -> MaintenanceReport:
    """Extract structured fire extinguisher report fields from a PDF."""
    prompt = (
        "Extract all maintenance report header fields, entity/client details, "
        "sign-off details, and every extinguisher row from this Portuguese SCIE / NP 4413 "
        "maintenance report PDF. Leave optional fields empty string if not present."
    )

    config = types.GenerateContentConfig(
        response_mime_type="application/json",
        response_schema=MaintenanceReport,
        temperature=0.0,  # Deterministic extraction
    )

    file_size = pdf_path.stat().st_size
    if file_size < 20 * 1024 * 1024:
        content_part = types.Part.from_bytes(
            data=pdf_path.read_bytes(),
            mime_type="application/pdf",
        )
        response = client.models.generate_content(
            model="gemini-3.5-flash-lite",
            contents=[content_part, prompt],
            config=config,
        )
    else:
        uploaded_file = client.files.upload(file=pdf_path)
        try:
            response = client.models.generate_content(
                model="gemini-3.5-flash-lite",
                contents=[uploaded_file, prompt],
                config=config,
            )
        finally:
            client.files.delete(name=uploaded_file.name)

    return MaintenanceReport.model_validate_json(response.text)


def save_outputs(pdf_path: Path, report: MaintenanceReport) -> None:
    """Save extracted data as JSON (for website API/pre-fill) and CSV (for spreadsheets)."""
    # 1. JSON file (complete nested structure for website pre-fill)
    json_path = pdf_path.with_suffix(".json")
    json_path.write_text(
        json.dumps(report.model_dump(), indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    # 2. CSV file (flattened rows combining report info + each extinguisher)
    csv_path = pdf_path.with_suffix(".csv")
    report_dict = report.model_dump(exclude={"extinguishers"})
    rows = []
    for item in report.extinguishers:
        rows.append({**report_dict, **item.model_dump()})

    if rows:
        with csv_path.open("w", newline="", encoding="utf-8-sig") as f:
            writer = csv.DictWriter(f, fieldnames=rows[0].keys())
            writer.writeheader()
            writer.writerows(rows)

    print(f"\nSaved JSON (for website): {json_path}")
    print(f"Saved CSV  (table view):  {csv_path}")


def main() -> None:
    if not os.environ.get("GEMINI_API_KEY"):
        raise RuntimeError(
            "GEMINI_API_KEY not found. Check that .env is in the same folder as this script."
        )

    pdf_path = select_pdf_file()
    if not pdf_path:
        print("No file selected. Exiting.")
        return

    print(f"Selected: {pdf_path}")
    print("Extracting structured report data...")

    report = extract_report_data(pdf_path)

    print("\n--- EXTRACTED JSON ---")
    print(json.dumps(report.model_dump(), indent=2, ensure_ascii=False))

    save_outputs(pdf_path, report)


if __name__ == "__main__":
    main()