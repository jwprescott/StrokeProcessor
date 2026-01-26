-- notify_stable_study.lua
-- Orthanc Lua script to trigger webhook when a DICOM study becomes stable
--
-- Environment Variables:
--   STUDY_WEBHOOK_URL: URL to POST webhook (default: http://app:8000/api/v1/webhooks/orthanc/stable-study)
--   WEBHOOK_API_KEY: Optional API key for X-API-Key header
--
-- The webhook fires when no new instances have been received for ORTHANC__STABLE_AGE seconds.

-- Get configuration from environment
local webhook_url = os.getenv("STUDY_WEBHOOK_URL") or
    "http://app:8000/api/v1/webhooks/orthanc/stable-study"
local api_key = os.getenv("WEBHOOK_API_KEY")

function OnStableStudy(studyId, tags, metadata)
    -- Extract study information from DICOM tags
    -- IMPORTANT: Only use study-level identifiers, NO PHI (patient name, ID, etc.)
    local studyUid = tags["StudyInstanceUID"]
    local modality = tags["ModalitiesInStudy"] or tags["Modality"] or "UNKNOWN"
    local studyDate = tags["StudyDate"]
    local description = tags["StudyDescription"]

    -- Get series count from Orthanc REST API
    local study = RestApiGet("/studies/" .. studyId)
    local studyJson = ParseJson(study)
    local seriesCount = 0
    if studyJson and studyJson["Series"] then
        seriesCount = #studyJson["Series"]
    end

    -- Build webhook payload matching StableStudyWebhook Pydantic model
    -- CRITICAL: No PHI in this payload!
    local payload = {
        studyUid = studyUid,
        orthancId = studyId,
        modality = modality,
        description = description,  -- Protocol name, not PHI
        studyDate = studyDate,
        timestamp = os.date("!%Y-%m-%dT%H:%M:%SZ"),  -- ISO 8601 UTC
        seriesCount = seriesCount
    }

    -- Log for debugging (study UID only, no PHI)
    print("[StrokeProcessor] Study stable: " .. studyUid .. " (" .. modality .. ", " .. seriesCount .. " series)")

    -- Build HTTP headers
    local headers = {
        ["Content-Type"] = "application/json"
    }
    if api_key and api_key ~= "" then
        headers["X-API-Key"] = api_key
    end

    -- Send webhook with error handling
    local success, response = pcall(function()
        return HttpPost(webhook_url, DumpJson(payload), headers)
    end)

    if success then
        print("[StrokeProcessor] Webhook sent successfully for study: " .. studyUid)
    else
        print("[StrokeProcessor] ERROR: Failed to send webhook for study: " .. studyUid)
        print("[StrokeProcessor] Error details: " .. tostring(response))
    end
end
