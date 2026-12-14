#!/usr/bin/env bash
set -euo pipefail

# Deploy TripBuddy using the official Google ADK CLI (`adk deploy`).
# Usage:
#   GOOGLE_CLOUD_PROJECT=my-project ./scripts/deploy.sh cloud_run
#   GOOGLE_CLOUD_PROJECT=my-project ./scripts/deploy.sh agent_engine

TARGET="${1:-cloud_run}"
PROJECT="${GOOGLE_CLOUD_PROJECT:?Set GOOGLE_CLOUD_PROJECT before deploying}"
REGION="${GOOGLE_CLOUD_LOCATION:-us-central1}"

case "${TARGET}" in
  cloud_run)
    adk deploy cloud_run \
      --project="${PROJECT}" \
      --region="${REGION}" \
      --service_name="tripbuddy-agent" \
      --with_ui \
      src/tripbuddy
    ;;
  agent_engine)
    adk deploy agent_engine \
      --project="${PROJECT}" \
      --region="${REGION}" \
      --display_name="TripBuddy Concierge Agent" \
      src/tripbuddy
    ;;
  *)
    echo "Unknown target '${TARGET}'. Use 'cloud_run' or 'agent_engine'." >&2
    exit 1
    ;;
esac
