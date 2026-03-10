#!/usr/bin/env bash
set -euo pipefail

# ---------------------------------------------------------------------------
# Enable NVIDIA GPU Time-Slicing on OpenShift
#
# Allows multiple pods to share a single physical GPU.
# After this script runs, the GPU node advertises 4 virtual GPUs
# instead of 1, so up to 4 pods can each request nvidia.com/gpu: 1.
#
# Prerequisites:
#   - Logged in to OpenShift (oc login)
#   - NVIDIA GPU Operator installed
#   - ClusterPolicy named 'gpu-cluster-policy' exists
# ---------------------------------------------------------------------------

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
CONFIGMAP="$SCRIPT_DIR/manifests/gpu-time-slicing.yaml"
CLUSTER_POLICY="gpu-cluster-policy"
GPU_NAMESPACE="nvidia-gpu-operator"

echo "============================================================"
echo " Enable NVIDIA GPU Time-Slicing"
echo "============================================================"
echo ""

if ! oc whoami &>/dev/null; then
  echo "ERROR: Not logged in to OpenShift."
  exit 1
fi
echo "Logged in as: $(oc whoami)"
echo ""

echo "Step 1: Checking current GPU sharing config..."
CURRENT_SHARING=$(oc get nodes -l nvidia.com/gpu.present=true \
  -o jsonpath='{.items[0].metadata.labels.nvidia\.com/gpu\.sharing-strategy}' 2>/dev/null || echo "none")
CURRENT_REPLICAS=$(oc get nodes -l nvidia.com/gpu.present=true \
  -o jsonpath='{.items[0].metadata.labels.nvidia\.com/gpu\.replicas}' 2>/dev/null || echo "1")
echo "  Current sharing strategy: $CURRENT_SHARING"
echo "  Current GPU replicas:     $CURRENT_REPLICAS"

if [[ "$CURRENT_SHARING" == "time-slicing" && "$CURRENT_REPLICAS" -gt 1 ]]; then
  echo ""
  echo "  Time-slicing is already enabled with $CURRENT_REPLICAS replicas."
  echo "  Nothing to do."
  exit 0
fi
echo ""

echo "Step 2: Applying time-slicing ConfigMap..."
oc apply -f "$CONFIGMAP"
echo "  ConfigMap 'gpu-time-slicing' created in '$GPU_NAMESPACE'."
echo ""

echo "Step 3: Patching ClusterPolicy '$CLUSTER_POLICY'..."
oc patch clusterpolicy "$CLUSTER_POLICY" \
  --type merge \
  -p '{"spec":{"devicePlugin":{"config":{"name":"gpu-time-slicing","default":"any"}}}}'
echo "  ClusterPolicy patched."
echo ""

echo "Step 4: Waiting for device plugin to restart..."
echo "  The NVIDIA device plugin daemonset will restart automatically."
echo "  This may take 30-60 seconds..."
sleep 10

TIMEOUT=120
ELAPSED=0
while [[ $ELAPSED -lt $TIMEOUT ]]; do
  REPLICAS=$(oc get nodes -l nvidia.com/gpu.present=true \
    -o jsonpath='{.items[0].status.allocatable.nvidia\.com/gpu}' 2>/dev/null || echo "1")
  if [[ "$REPLICAS" -gt 1 ]]; then
    echo ""
    echo "  GPU node now advertises $REPLICAS virtual GPUs."
    break
  fi
  sleep 5
  ELAPSED=$((ELAPSED + 5))
  echo "  Waiting... ($ELAPSED/${TIMEOUT}s)"
done

if [[ $ELAPSED -ge $TIMEOUT ]]; then
  echo ""
  echo "  WARNING: Timed out waiting for GPU replicas to update."
  echo "  Check the device plugin pod in '$GPU_NAMESPACE':"
  echo "    oc get pods -n $GPU_NAMESPACE -l app=nvidia-device-plugin-daemonset"
  echo "  The change may still be propagating."
fi

echo ""
echo "Step 5: Verification"
GPU_PRODUCT=$(oc get nodes -l nvidia.com/gpu.present=true \
  -o jsonpath='{.items[0].metadata.labels.nvidia\.com/gpu\.product}' 2>/dev/null || echo "unknown")
GPU_MEMORY=$(oc get nodes -l nvidia.com/gpu.present=true \
  -o jsonpath='{.items[0].metadata.labels.nvidia\.com/gpu\.memory}' 2>/dev/null || echo "unknown")
FINAL_REPLICAS=$(oc get nodes -l nvidia.com/gpu.present=true \
  -o jsonpath='{.items[0].status.allocatable.nvidia\.com/gpu}' 2>/dev/null || echo "?")
SHARING=$(oc get nodes -l nvidia.com/gpu.present=true \
  -o jsonpath='{.items[0].metadata.labels.nvidia\.com/gpu\.sharing-strategy}' 2>/dev/null || echo "?")

echo "  GPU:              $GPU_PRODUCT ($GPU_MEMORY MB)"
echo "  Sharing strategy: $SHARING"
echo "  Allocatable GPUs: $FINAL_REPLICAS"
echo ""
echo "Done. You can now deploy multiple GPU workloads on this node."
