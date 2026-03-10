#!/usr/bin/env bash
set -euo pipefail

# Builds a custom Llama Stack image with llama-stack-provider-trustyai-fms
# pre-installed, using OpenShift's internal build system (oc new-build).
#
# The image is built in a separate namespace (ai-builds) to avoid
# NetworkPolicy restrictions in ai-agents.

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$SCRIPT_DIR/../config.sh"

BUILD_NAMESPACE="${BUILD_NAMESPACE:-ai-builds}"
BUILD_NAME="llama-stack-agent"
IMAGE_REF="image-registry.openshift-image-registry.svc:5000/${BUILD_NAMESPACE}/${BUILD_NAME}:latest"

echo "============================================================"
echo " PRD-02 | Build: Custom Llama Stack Image"
echo "============================================================"
echo ""
echo "  Namespace:  $BUILD_NAMESPACE"
echo "  Image:      $IMAGE_REF"
echo "  Dockerfile: $SCRIPT_DIR/Dockerfile"
echo ""

# -- Check if image already exists -------------------------------------------
echo "Checking if image already exists..."
EXISTING=$(oc get istag "${BUILD_NAME}:latest" -n "$BUILD_NAMESPACE" \
  -o jsonpath='{.image.metadata.name}' 2>/dev/null || echo "")

if [[ -n "$EXISTING" ]]; then
  echo "  Image already exists (sha: ${EXISTING:0:12}...)."
  read -rp "  Rebuild anyway? (y/N) " rebuild
  if [[ "$rebuild" != "y" && "$rebuild" != "Y" ]]; then
    echo "  Skipping build."
    exit 0
  fi
fi
echo ""

# -- Create build namespace if needed ----------------------------------------
echo "Ensuring namespace '$BUILD_NAMESPACE' exists..."
oc create namespace "$BUILD_NAMESPACE" --dry-run=client -o yaml | oc apply -f -
echo ""

# -- Start or trigger build --------------------------------------------------
BC_EXISTS=$(oc get bc "$BUILD_NAME" -n "$BUILD_NAMESPACE" -o name 2>/dev/null || echo "")

if [[ -z "$BC_EXISTS" ]]; then
  echo "Creating new build config..."
  oc new-build \
    --name="$BUILD_NAME" \
    --binary \
    --strategy=docker \
    -n "$BUILD_NAMESPACE"
  echo ""
fi

echo "Starting build from $SCRIPT_DIR ..."
oc start-build "$BUILD_NAME" \
  --from-dir="$SCRIPT_DIR" \
  --follow \
  -n "$BUILD_NAMESPACE"
echo ""

# -- Verify -------------------------------------------------------------------
echo "Verifying image..."
oc get istag "${BUILD_NAME}:latest" -n "$BUILD_NAMESPACE" \
  -o jsonpath='  Image: {.image.dockerImageReference}{"\n"}' 2>/dev/null || {
    echo "  WARNING: Could not verify image tag."
  }
echo ""

echo "============================================================"
echo " Build complete: $IMAGE_REF"
echo "============================================================"
echo ""
echo "  Used by: LLAMA_STACK_IMAGE in config.sh"
echo "  Deploy:  ./scripts/03-deploy-llama-stack.sh"
