#!/usr/bin/env bash
# Run in your personal Google Cloud shell after creating a billing-enabled personal project.
set -euo pipefail

: "${PERSONAL_PROJECT:?Set the project ID of a personal, billing-enabled project}"
: "${BRIEFING_GMAIL_ADDRESS:?Set the personal Gmail address that owns the project}"
RUN_REGION="${RUN_REGION:-us-west1}"
BRIEFING_BUCKET="${BRIEFING_BUCKET:-$PERSONAL_PROJECT-ai-archive}"
RUNTIME_SA="briefing-runtime@$PERSONAL_PROJECT.iam.gserviceaccount.com"
SCHEDULER_SA="briefing-scheduler@$PERSONAL_PROJECT.iam.gserviceaccount.com"

if [[ "$BRIEFING_GMAIL_ADDRESS" != *@gmail.com || "$(gcloud config get-value account)" != "$BRIEFING_GMAIL_ADDRESS" ]]; then
  printf '%s\n' 'Sign into gcloud with the same personal Gmail that will send the briefing.'
  exit 2
fi
parent="$(gcloud projects describe "$PERSONAL_PROJECT" --format='value(parent.type)')"
if [[ -n "$parent" ]]; then
  printf '%s\n' 'Use a standalone personal project for this briefing.'
  exit 2
fi
gcloud services enable run.googleapis.com cloudscheduler.googleapis.com \
  artifactregistry.googleapis.com cloudbuild.googleapis.com secretmanager.googleapis.com \
  gmail.googleapis.com storage.googleapis.com iam.googleapis.com --project="$PERSONAL_PROJECT"
if ! gcloud storage buckets describe "gs://$BRIEFING_BUCKET" --project="$PERSONAL_PROJECT" >/dev/null 2>&1; then
  gcloud storage buckets create "gs://$BRIEFING_BUCKET" --project="$PERSONAL_PROJECT" \
    --location="$RUN_REGION" --uniform-bucket-level-access --public-access-prevention
fi
for name in briefing-runtime briefing-scheduler; do
  if ! gcloud iam service-accounts describe "$name@$PERSONAL_PROJECT.iam.gserviceaccount.com" --project="$PERSONAL_PROJECT" >/dev/null 2>&1; then
    gcloud iam service-accounts create "$name" --project="$PERSONAL_PROJECT"
  fi
done
for role in roles/storage.objectViewer roles/storage.objectCreator; do
  gcloud storage buckets add-iam-policy-binding "gs://$BRIEFING_BUCKET" --project="$PERSONAL_PROJECT" \
    --member="serviceAccount:$RUNTIME_SA" --role="$role" --quiet
done
if ! gcloud secrets describe briefing-gmail-auth --project="$PERSONAL_PROJECT" >/dev/null 2>&1; then
  gcloud secrets create briefing-gmail-auth --replication-policy=automatic --project="$PERSONAL_PROJECT"
fi
gcloud secrets add-iam-policy-binding briefing-gmail-auth --project="$PERSONAL_PROJECT" \
  --member="serviceAccount:$RUNTIME_SA" --role=roles/secretmanager.secretAccessor --quiet
if ! gcloud artifacts repositories describe briefing --location="$RUN_REGION" --project="$PERSONAL_PROJECT" >/dev/null 2>&1; then
  gcloud artifacts repositories create briefing --repository-format=docker --location="$RUN_REGION" --project="$PERSONAL_PROJECT"
fi
printf '%s\n' "RUN_REGION=$RUN_REGION" "SCHEDULER_REGION=$RUN_REGION" \
  "BRIEFING_BUCKET=$BRIEFING_BUCKET" "RUNTIME_SA=$RUNTIME_SA" "SCHEDULER_SA=$SCHEDULER_SA"
