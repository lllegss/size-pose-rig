# Size Pose Rig

[日本語ガイド](README.md) · [Terms of use](TERMS.en.md)

Pose two free Blender figures for illustration, comics and animation. Move a hand, bend the spine or start with a full-body pose. Both figures have the same controls.

**Commercial images and videos are welcome. No credit required. Please do not redistribute or resell the models.**

**[Download both figures · ZIP v1.1.0](https://github.com/lllegss/size-pose-rig/releases/download/v1.1.0/SizePose-Rig-v1.1.0.zip)**

![Hand controls in Blender](panel-en.png)

## Make your first pose

1. Extract the ZIP and open `SizePose-female.blend` or `SizePose-male.blend`. Both files were tested in Blender 5.3.1.
2. In the 3D Viewport, press **N** if the sidebar is hidden. Open **Size Pose** and choose **English** at the top. The panel starts in Japanese if Blender uses Japanese, and English otherwise. Your choice is stored with the scene when you save the file.
3. Select **L Hand**, press **G**, move the mouse and click to confirm. Press **R** to rotate the wrist. Use **Elbow Swivel** to move the elbow while keeping the hand in place. Blue marks the figure’s left side and red marks its right.
4. Select **Spine**. Use **Fwd** or **Back** to bend the torso, **Twist** to turn it, and **Side** to lean sideways. Each click moves 5°. Hold **Shift** for 1° steps or type an angle in the middle field.
5. Choose **Reset Part** to clear the selected spine control or **Reset Spine** to clear all three. **Ctrl+Z** undoes a step. **Reset Full Pose** restores the starting pose.

### If the Size Pose tab is missing

The panel uses an embedded Python script. Check the download source and the included [script](sizepose_clean_ui.py). Only allow script execution for this file if you trust it. You do not need to change Blender’s global security settings. With scripts disabled, the IK handles and armature custom properties still work.

## Fine-tune the pose

![A 15° bend using Lumbar](spine-en.png)

| Goal | Control |
| --- | --- |
| Start with a squat or a tiptoe pose | Open **Pose Presets**. A preset affects the whole figure and sets the arms and legs to IK. |
| Bend at the hips or lower the body | Move or rotate **Pelvis**. |
| Adjust just the lower or upper back | **Lumbar** adjusts the lower two segments. **Thoracic** adjusts the upper two. Both add to **Spine**. |
| Keep the hands on a table | Click **Hands Follow Torso** to switch to **Hands Fixed in Space**. |
| Rotate individual joints | Click **Arms IK** or **Legs IK** to switch to FK. Click again to return to IK. |
| Shape a fist or adjust one finger | Change **Grip** on the desired side. Enable **Digits** for finger and toe controls, then rotate a control with **R**. |
| Raise a heel | Use **Heel Raise** with the legs in IK. |
| Prevent the elbows or knees from bending backwards | Leave **Limits** enabled. |

Body proportions are fixed. Extreme poses can cause mesh overlap or place a target beyond reach. IK/FK switching applies to the current pose. It does not convert a whole animation or insert keyframes.

## Usage

See the [terms and credits](TERMS.en.md) for the models. The [panel code](sizepose_clean_ui.py) is available under [GPL-3.0-or-later](GPL-3.0-or-later.txt).
