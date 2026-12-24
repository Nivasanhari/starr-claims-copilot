# Starr Health Claims Copilot

AI-powered health insurance claim processing application developed for AccioJob India AI Open 2026 — Forward Deployed Engineer, Scale.

## Project Overview

Starr Health Claims Copilot aims to automate insurance document processing, policy adjudication and fraud detection while providing transparent, traceable recommendations to claims officers.

The application combines OCR, deterministic business rules and planned Generative AI integration.

## Features

- [x] PDF and image OCR
- [x] Document classification
- [x] Structured field extraction
- [x] Multi-document claim consolidation
- [x] Source document tracking
- [x] Billing line-item extraction
- [x] Non-payable item deductions
- [x] Policy-specific co-payment
- [x] Room rent limits and proportional deductions
- [x] M7 date-based policy versioning
- [x] Day-care classification
- [x] Non-network hospital co-payment
- [x] M7 automated unit tests
- [ ] Waiting periods and policy sub-limits
- [ ] Asynchronous ingestion and retries
- [ ] LLM and RAG integration
- [ ] Fraud detection
- [ ] Officer review dashboard
- [ ] SOAP API integration
- [ ] Audit logging
- [ ] Gold-standard evaluations
- [ ] Live deployment

## Technology Stack

| Technology | Purpose |
|---|---|
| Python 3.11 | Application development |
| Tesseract OCR | Image text recognition |
| PyMuPDF | PDF processing |
| Pillow | Image processing |
| Regular Expressions | Structured data extraction |
| unittest | Automated testing |
| Ollama and Qwen3 | Planned local LLM integration |
| Git and GitHub | Version control |

## Development Status

### Day 1 — December 21, 2026

- Initialised the Python project and virtual environment.
- Created a public GitHub repository.
- Configured Tesseract OCR.
- Implemented reusable PDF and image text extraction.

### Day 2 — December 22, 2026

- Implemented document classification.
- Developed Regex-based structured field extraction.
- Built a multi-document processing pipeline.
- Consolidated claim information with source document references.
- Successfully classified all five documents belonging to CLM001.

### Day 3 — December 23, 2026

- Implemented billing line-item extraction.
- Developed the deterministic insurance rules engine.
- Added non-payable deductions and policy-specific co-payment logic.
- Implemented room rent limits and proportional deductions.

### Day 4 — December 24, 2026

- Implemented the M7 change request.
- Added admission-date-based policy versioning.
- Implemented day-care claim classification and room rent deduction exemption.
- Added 15% non-network hospital co-payment, capped at 30% combined co-payment.
- Successfully executed five automated M7 unit tests.
- Began setting up Ollama for local LLM integration.

## M7 Change Request

The revised rules apply to claims with an admission date on or after January 1, 