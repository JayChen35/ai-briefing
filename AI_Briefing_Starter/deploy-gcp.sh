#!/usr/bin/env bash
# Run voluntarily from your personal project. Build/push the tagged image first.
set -euo pipefail
: "${PERSONAL_PROJECT:?Set your personal GCP project ID}"
: "${RUN_REGION:?Set your Cloud Run region}"
: "${SCHEDULER_REGION:?Set your Cloud Scheduler region}"
: "${BRIEFING_BUCKET:?Set the existing private archive bucket name}"
: "${IMAGE:?Set the already-built image URL, preferably an immutable digest}"
: "${RUNTIME_SA:?Set the runtime service account email}"
: "${SCHEDULER_SA:?Set the Scheduler service account email}"
BRIEFING_TZ="${BRIEFING_TZ:-America/Los_Angeles}"

if [[ "${1:-}" != "--deploy-jobs" && "${1:-}" != "--enable-schedules" ]]; then
  printf '%s\n' 'Choose --deploy-jobs to create job definitions or --enable-schedules to additionally create active schedules.'
  exit 2
fi
if [[ "${1:-}" == "--enable-schedules" ]]; then
  : "${BRIEFING_GMAIL_SECRET:?Set the personal Gmail Secret Manager name and numbered version}"
  : "${BRIEFING_GMAIL_ADDRESS:?Set your personal Gmail sender and recipient}"
  : "${BRIEFING_FIRST_DAY:?Set the first issue date as YYYY-MM-DD}"
fi

deploy_job() {
  local name="$1" task="$2" job_timeout="$3"
  local environment="BRIEFING_BUCKET=$BRIEFING_BUCKET,BRIEFING_TZ=$BRIEFING_TZ"
  local arguments="$task"
  local secrets=()
  local secret_bindings=()
  if [[ -n "${BRIEFING_GMAIL_SECRET:-}" ]]; then
    : "${BRIEFING_GMAIL_ADDRESS:?Set your personal Gmail sender and recipient}"
    : "${BRIEFING_FIRST_DAY:?Set the first issue date as YYYY-MM-DD}"
    environment="$environment,BRIEFING_GMAIL_ADDRESS=$BRIEFING_GMAIL_ADDRESS,BRIEFING_FIRST_DAY=$BRIEFING_FIRST_DAY"
    arguments="$arguments,--send"
    secret_bindings+=("BRIEFING_GMAIL_AUTH=$BRIEFING_GMAIL_SECRET")
    if [[ "$task" == "issue" ]]; then
      arguments="$arguments,--scheduled"
    fi
  fi
  if [[ "$task" == "issue" && -n "${MODEL_KEY_SECRET:-}" ]]; then
    : "${BRIEFING_MODEL:?Set the model name when enabling inference}"
    arguments="$arguments,--use-model"
    environment="$environment,BRIEFING_MODEL=$BRIEFING_MODEL"
    secret_bindings+=("BRIEFING_MODEL_KEY=$MODEL_KEY_SECRET")
  fi
  if (( ${#secret_bindings[@]} )); then
    local IFS=,
    secrets=(--update-secrets="${secret_bindings[*]}")
  fi
  gcloud run jobs deploy "$name" --project="$PERSONAL_PROJECT" --region="$RUN_REGION" \
    --image="$IMAGE" --service-account="$RUNTIME_SA" \
    --update-env-vars="$environment" --args="$arguments" "${secrets[@]}" \
    --tasks=1 --parallelism=1 --cpu=1 --memory=512Mi \
    --task-timeout="$job_timeout" --max-retries=1
  gcloud run jobs add-iam-policy-binding "$name" --project="$PERSONAL_PROJECT" --region="$RUN_REGION" \
    --member="serviceAccount:$SCHEDULER_SA" --role=roles/run.invoker --quiet
}

add_schedule() {
  local name="$1" cron="$2" action
  local url="https://run.googleapis.com/v2/projects/$PERSONAL_PROJECT/locations/$RUN_REGION/jobs/$name:run"
  if gcloud scheduler jobs describe "$name" --project="$PERSONAL_PROJECT" --location="$SCHEDULER_REGION" >/dev/null 2>&1; then
    action="update"
  else
    action="create"
  fi
  gcloud scheduler jobs "$action" http "$name" --project="$PERSONAL_PROJECT" \
    --location="$SCHEDULER_REGION" --schedule="$cron" --time-zone="$BRIEFING_TZ" \
    --uri="$url" --http-method=POST --message-body='{}' \
    --oauth-service-account-email="$SCHEDULER_SA" --oauth-token-scope=https://www.googleapis.com/auth/cloud-platform
}

if [[ -n "${BRIEFING_GMAIL_SECRET:-}" ]] &&
   [[ "$(gcloud config get-value account)" != "$BRIEFING_GMAIL_ADDRESS" ]]; then
  printf '%s\n' 'Use gcloud under your personal Gmail before deploying Gmail jobs.'
  exit 2
fi

deploy_job briefing-issue issue 900s
deploy_job briefing-watch watch 180s
if [[ "$1" == "--enable-schedules" ]]; then
  gcloud run jobs execute briefing-issue --project="$PERSONAL_PROJECT" --region="$RUN_REGION" --args=gmail-check --wait
  gcloud run jobs execute briefing-watch --project="$PERSONAL_PROJECT" --region="$RUN_REGION" --wait
  add_schedule briefing-issue '0 12 * * *'
  add_schedule briefing-watch '*/30 * * * *'
fi
