#!/bin/sh
# Build and deploy the GPU separation service. MIN=1 keeps one L4 warm (≈$25–35/day); default 0 = pay per use.
set -eu
ACC="--project viberick --account jaeho.shin@viberick.com"
IMG=asia-northeast3-docker.pkg.dev/viberick/viberick-dub/sep-gpu:$(date +%Y%m%d-%H%M)
cd "$(dirname "$0")"
gcloud builds submit $ACC --region asia-northeast3 --machine-type e2-highcpu-8 --tag "$IMG" .
gcloud run deploy viberick-dub-sep $ACC --region asia-southeast1 --image "$IMG" \
  --gpu 1 --gpu-type nvidia-l4 --no-gpu-zonal-redundancy --cpu 4 --memory 16Gi \
  --concurrency 1 --max-instances 3 --min-instances "${MIN:-0}" --timeout 900 --no-cpu-throttling \
  --service-account viberick-dub@viberick.iam.gserviceaccount.com --no-allow-unauthenticated
gcloud run services add-iam-policy-binding viberick-dub-sep $ACC --region asia-southeast1 \
  --member serviceAccount:viberick-dub@viberick.iam.gserviceaccount.com --role roles/run.invoker >/dev/null
gcloud run services describe viberick-dub-sep $ACC --region asia-southeast1 --format="value(status.url)"
