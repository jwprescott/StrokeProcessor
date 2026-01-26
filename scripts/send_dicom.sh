#!/bin/bash
# send_dicom.sh - Send DICOM files to Orthanc using C-STORE (like a real scanner)
#
# Usage:
#   ./scripts/send_dicom.sh test_data/dicom/*.dcm
#   ./scripts/send_dicom.sh test_data/dicom/study1/
#   find test_data/dicom -name "*.dcm" | xargs ./scripts/send_dicom.sh
#
# Environment Variables:
#   ORTHANC_HOST  - Orthanc hostname (default: localhost)
#   ORTHANC_PORT  - Orthanc DICOM port (default: 4242)
#   ORTHANC_AET   - Orthanc AE Title (default: STROKEPROC)
#   SENDER_AET    - Sender AE Title (default: SCANNER_SIM)

set -e

# Configuration with defaults
ORTHANC_HOST="${ORTHANC_HOST:-localhost}"
ORTHANC_PORT="${ORTHANC_PORT:-4242}"
ORTHANC_AET="${ORTHANC_AET:-STROKEPROC}"
SENDER_AET="${SENDER_AET:-SCANNER_SIM}"

# Check if storescu is available
if ! command -v storescu &> /dev/null; then
    echo "ERROR: storescu not found. Install DCMTK:"
    echo "  apt-get install dcmtk"
    exit 1
fi

# Check arguments
if [ $# -eq 0 ]; then
    echo "Usage: $0 <dicom_files_or_directories...>"
    echo ""
    echo "Examples:"
    echo "  $0 test_data/dicom/*.dcm"
    echo "  $0 test_data/dicom/study1/"
    echo "  find test_data/dicom -name '*.dcm' | xargs $0"
    echo ""
    echo "Environment:"
    echo "  ORTHANC_HOST=$ORTHANC_HOST"
    echo "  ORTHANC_PORT=$ORTHANC_PORT"
    echo "  ORTHANC_AET=$ORTHANC_AET"
    echo "  SENDER_AET=$SENDER_AET"
    exit 1
fi

echo "Sending DICOM files to Orthanc..."
echo "  Host: $ORTHANC_HOST:$ORTHANC_PORT"
echo "  Called AET: $ORTHANC_AET"
echo "  Calling AET: $SENDER_AET"
echo ""

# Send using storescu
# -v: verbose
# -aet: calling AE title (our simulated scanner)
# -aec: called AE title (Orthanc)
storescu -v \
    -aet "$SENDER_AET" \
    -aec "$ORTHANC_AET" \
    "$ORTHANC_HOST" "$ORTHANC_PORT" \
    "$@"

echo ""
echo "Done. Check Orthanc logs for study stability and webhook trigger."
