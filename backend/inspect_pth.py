import os
import sys
import torch

PTH_PATH_ROOT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "telemetry_predictor_model.pth")
PTH_PATH_MODELS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "models", "telemetry_predictor_model.pth")

target_path = PTH_PATH_ROOT if os.path.exists(PTH_PATH_ROOT) else PTH_PATH_MODELS

print(f"=== INSPECTING: {target_path} ===")
print(f"File Size: {os.path.getsize(target_path)} bytes")

try:
    checkpoint = torch.load(target_path, map_location="cpu")
    print(f"Loaded object type: {type(checkpoint)}")

    if isinstance(checkpoint, dict):
        print(f"\nDictionary keys: {list(checkpoint.keys())}")
        
        # Check if it is a state dict or wrapper dict
        is_state_dict = all(isinstance(v, torch.Tensor) for v in checkpoint.values())
        print(f"Is pure state_dict of tensors: {is_state_dict}")

        print("\n--- Layers and Shapes ---")
        total_params = 0
        for k, v in checkpoint.items():
            if isinstance(v, torch.Tensor):
                print(f"  {k}: shape={list(v.shape)}, dtype={v.dtype}")
                total_params += v.numel()
            else:
                print(f"  {k}: type={type(v)}, value={str(v)[:100]}")
        print(f"\nTotal parameters: {total_params:,}")

    elif isinstance(checkpoint, torch.nn.Module):
        print("\nLoaded full nn.Module instance:")
        print(checkpoint)
        total_params = sum(p.numel() for p in checkpoint.parameters())
        print(f"Total parameters: {total_params:,}")
    else:
        print(f"Unknown structure: {checkpoint}")

except Exception as e:
    print(f"Failed to load with torch.load: {e}")
    import traceback
    traceback.print_exc()
