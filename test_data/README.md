# Test Data Directory

Place your **anonymized** DICOM studies in the `dicom/` subdirectory for testing.

## Usage

```bash
# Send all DICOM files to Orthanc
./scripts/send_dicom.sh test_data/dicom/*.dcm

# Or if files are in subdirectories
find test_data/dicom -name "*.dcm" -exec ./scripts/send_dicom.sh {} +
```

## Directory Structure

```
test_data/
└── dicom/
    ├── study_1/
    │   ├── series_1/
    │   │   ├── instance_001.dcm
    │   │   └── instance_002.dcm
    │   └── series_2/
    │       └── ...
    └── study_2/
        └── ...
```

## Important

- **NEVER commit PHI** - All DICOM files in this directory are gitignored
- Use properly **anonymized/de-identified** studies only
- The `dicom/` directory contents are excluded from git
