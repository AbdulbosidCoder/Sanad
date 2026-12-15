#!/bin/sh
# Creates the photo bucket once and lets anyone read files by their exact address.
# Listing the bucket stays forbidden. Safe to run on every start.
set -eu
mc alias set local http://minio:9000 "$MINIO_ROOT_USER" "$MINIO_ROOT_PASSWORD" >/dev/null
mc mb --ignore-existing "local/$S3_BUCKET"
sed "s/BUCKET/$S3_BUCKET/" /init/public-read.json > /tmp/policy.json
mc anonymous set-json /tmp/policy.json "local/$S3_BUCKET"
echo "bucket $S3_BUCKET ready"
