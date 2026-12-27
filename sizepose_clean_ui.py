# SPDX-License-Identifier: GPL-3.0-or-later
"""Size Pose Clean Rig — Minimal Step 3 Panel (3D Viewport -> N -> Size Pose)."""
import math
import bpy
from mathutils import Euler, Vector, Quaternion


# Store the override with this scene. Never change Blender's locale.
_LANGUAGE = "sizepose_panel_language"


def _language(context):
    default = "JA" if bpy.app.translations.locale.lower().startswith("ja") else "EN"
    return context.scene.get(_LANGUAGE, default) if context.scene else default


class SIZEPOSE_CLEAN_OT_language(bpy.types.Operator):
    bl_idname = "sizepose_clean.language"
    bl_label = "日本語 / English"
    bl_options = {"INTERNAL"}

    language: bpy.props.EnumProperty(items=(("JA", "日本語", ""), ("EN", "English", "")))

    def execute(self, context):
        context.scene[_LANGUAGE] = self.language
        for window in context.window_manager.windows:
            for area in window.screen.areas:
                if area.type == "VIEW_3D":
                    area.tag_redraw()
        return {"FINISHED"}


class _PanelOperator:
    @classmethod
    def description(cls, context, properties):
        if _language(context) == "EN":
            return cls.hint_en
        return getattr(cls, "bl_description", "") or cls.bl_label


def _find_arm(context):
    obj = context.active_object
    if obj and obj.type == "ARMATURE" and "hand_grip_L" in obj:
        return obj
    if obj and obj.parent and obj.parent.type == "ARMATURE" and "hand_grip_L" in obj.parent:
        return obj.parent
    for o in bpy.data.objects:
        if o.type == "ARMATURE" and "hand_grip_L" in o:
            return o
    return None


def _reset_arm(arm):
    for pb in arm.pose.bones:
        pb.location = (0.0, 0.0, 0.0)
        pb.rotation_euler = (0.0, 0.0, 0.0)
        pb.rotation_quaternion = (1.0, 0.0, 0.0, 0.0)
        pb.scale = (1.0, 1.0, 1.0)
    for k in ("hand_grip_L", "hand_grip_R", "heel_raise_L", "heel_raise_R",
              "elbow_swivel_L", "elbow_swivel_R", "knee_swivel_L", "knee_swivel_R"):
        if k in arm:
            arm[k] = 0.0


class SIZEPOSE_CLEAN_OT_select_ctrl(_PanelOperator, bpy.types.Operator):
    hint_en = "Select this control"
    bl_idname = "sizepose_clean.select_ctrl"
    bl_label = "部位コントローラーを選択"
    bl_options = {"REGISTER", "UNDO"}

    bone_name: bpy.props.StringProperty(default="ctrl_hand_ik.L")
    allow_move: bpy.props.BoolProperty(default=True)

    def execute(self, context):
        arm = _find_arm(context)
        if arm is None or self.bone_name not in arm.pose.bones:
            return {"CANCELLED"}
        # Also resolve shortcuts saved while the opposite mode was active.
        for key, ctrl, joint in (("arms", "ctrl_hand_ik", "hand"), ("legs", "ctrl_foot_ik", "ankle")):
            fk = arm[key + "_fk_mode"]
            if self.bone_name[:-2] in (ctrl, joint):
                self.bone_name = (joint if fk else ctrl) + self.bone_name[-2:]
                self.allow_move = not fk
        bpy.context.view_layer.objects.active = arm
        if arm.mode != "POSE":
            bpy.ops.object.mode_set(mode="POSE")
        for pb in arm.pose.bones:
            sel = (pb.name == self.bone_name)
            if hasattr(pb, "select"):
                pb.select = sel
            elif hasattr(pb.bone, "select"):
                pb.bone.select = sel
        arm.data.bones.active = arm.data.bones[self.bone_name]
        # Auto-tune 3D Gizmo: rotate-only for chest/head/shoulders, move+rotate for hands/feet/pelvis!
        for area in context.screen.areas if context.screen else ():
            if area.type == "VIEW_3D":
                for sp in area.spaces:
                    if sp.type == "VIEW_3D":
                        sp.show_gizmo = True
                        sp.show_gizmo_object_translate = self.allow_move
                        sp.show_gizmo_object_rotate = True
                        sp.show_gizmo_object_scale = False
        return {"FINISHED"}


class SIZEPOSE_CLEAN_OT_toggle_poles(_PanelOperator, bpy.types.Operator):
    hint_en = "Show or hide elbow and knee pole controls"
    bl_idname = "sizepose_clean.toggle_poles"
    bl_label = "肘・膝ポール表示切替"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        arm = _find_arm(context)
        if arm is None:
            return {"CANCELLED"}
        col = arm.data.collections.get("Poles (Optional)")
        if col:
            col.is_visible = not col.is_visible
        return {"FINISHED"}


def _set_world_delta(arm, bone_name, delta_xyz):
    pb = arm.pose.bones.get(bone_name)
    if pb is None:
        return
    inv = (arm.matrix_world @ pb.bone.matrix_local).to_3x3().inverted()
    pb.location = inv @ Vector(delta_xyz)


def _set_rot_deg(arm, bone_name, rx=0.0, ry=0.0, rz=0.0):
    pb = arm.pose.bones.get(bone_name)
    if pb is None:
        return
    pb.rotation_mode = "XYZ"
    pb.rotation_euler = Euler((math.radians(rx), math.radians(ry), math.radians(rz)), "XYZ")


class SIZEPOSE_CLEAN_OT_test_pose(_PanelOperator, bpy.types.Operator):
    hint_en = "Apply a full-body pose and switch the limbs to IK"
    bl_idname = "sizepose_clean.test_pose"
    bl_label = "テストポーズを適用"
    bl_options = {"REGISTER", "UNDO"}

    preset: bpy.props.StringProperty(default="reset")

    def execute(self, context):
        arm = _find_arm(context)
        if arm is None:
            return {"CANCELLED"}
        if self.preset != "reset":
            # Presets use IK handles, even if the artist edited in FK.
            for limb in ("arms", "legs"):
                if arm[limb + "_fk_mode"]:
                    _switch_limb(arm, limb == "arms", False)
        _reset_arm(arm)

        p = self.preset
        if p == "tiptoe":
            # Full standing tiptoe: raise both heels around the broad ball & shift pelvis over balls
            # (Hands follow torso automatically when hands_follow_torso is ON!)
            arm["heel_raise_L"] = 1.0
            arm["heel_raise_R"] = 1.0
            _set_world_delta(arm, "ctrl_pelvis", (0.0, -0.045, 0.068))
            _set_world_delta(arm, "ctrl_hand_ik.L", (0.04, -0.04, 0.0))
            _set_world_delta(arm, "ctrl_hand_ik.R", (-0.04, -0.04, 0.0))
            arm["hand_grip_L"] = 0.25
            arm["hand_grip_R"] = 0.25
        elif p == "tiptoe_squat":
            # Tiptoe crouch: both heels up while pelvis drops cleanly
            arm["heel_raise_L"] = 1.0
            arm["heel_raise_R"] = 1.0
            _set_world_delta(arm, "ctrl_pelvis", (0.0, 0.04, -0.28))
            _set_rot_deg(arm, "ctrl_chest", rx=14)
        elif p == "squat":
            # Flat-footed squat: both soles stay flat on Z=0, hands ride cleanly forward with torso!
            _set_world_delta(arm, "ctrl_pelvis", (0.0, 0.06, -0.34))
            _set_rot_deg(arm, "ctrl_chest", rx=16)
            _set_world_delta(arm, "ctrl_hand_ik.L", (-0.12, -0.26, 0.28))
            _set_world_delta(arm, "ctrl_hand_ik.R", (0.12, -0.26, 0.28))
        elif p == "ankle_plantar":
            # Natural human full pointe (~+66 deg relative to shin: +54 deg ankle + subtle +12 deg arch, firm foot!)
            _set_world_delta(arm, "ctrl_foot_ik.L", (0.0, -0.05, 0.14))
            _set_rot_deg(arm, "ctrl_foot_ik.L", rx=90)
        elif p == "ankle_dorsi":
            # Lift L foot slightly & true -35 deg relative dorsiflexion (accounts for shin forward tilt!)
            _set_world_delta(arm, "ctrl_foot_ik.L", (0.0, -0.03, 0.08))
            _set_rot_deg(arm, "ctrl_foot_ik.L", rx=-20)
        elif p == "ankle_tilt":
            # Lift both feet slightly: L inversion (+22) / R eversion (-22)
            _set_world_delta(arm, "ctrl_foot_ik.L", (0.0, -0.04, 0.06))
            _set_rot_deg(arm, "ctrl_foot_ik.L", ry=22)
            _set_world_delta(arm, "ctrl_foot_ik.R", (0.0, -0.04, 0.06))
            _set_rot_deg(arm, "ctrl_foot_ik.R", ry=22)
        elif p == "hands_grip":
            # L fist (+1.0) + R open (-1.0) with forearm twist in front of body
            arm["hand_grip_L"] = 1.0
            arm["hand_grip_R"] = -1.0
            _set_world_delta(arm, "ctrl_hand_ik.L", (-0.22, -0.28, 0.24))
            _set_rot_deg(arm, "ctrl_hand_ik.L", ry=-75)
            _set_world_delta(arm, "ctrl_hand_ik.R", (0.22, -0.28, 0.24))
            _set_rot_deg(arm, "ctrl_hand_ik.R", ry=75)
        elif p == "arms_overhead":
            # Natural tall Banzai 155-deg reach with inward-facing palms & SC->AC->GH trapezius/deltoid lift!
            _set_world_delta(arm, "ctrl_hand_ik.L", (-0.22, -0.02, 0.90))
            _set_rot_deg(arm, "ctrl_hand_ik.L", ry=-68)
            _set_world_delta(arm, "ctrl_hand_ik.R", ( 0.22, -0.02, 0.90))
            _set_rot_deg(arm, "ctrl_hand_ik.R", ry=68)
            arm["elbow_swivel_L"] = -18.0
            arm["elbow_swivel_R"] = 18.0
        elif p == "hands_point":
            # Additive override demo: hand_grip_L = 1.0 (fist) + direct FK index straighten!
            arm["hand_grip_L"] = 1.0
            _set_world_delta(arm, "ctrl_hand_ik.L", (-0.20, -0.30, 0.24))
            _set_rot_deg(arm, "ctrl_hand_ik.L", ry=-65)
            _set_rot_deg(arm, "index_01.L", rx=-82, rz=2)
            _set_rot_deg(arm, "index_02.L", rx=-98)
            _set_rot_deg(arm, "index_03.L", rx=-58)

        arm.update_tag(refresh={"DATA"})
        context.view_layer.update()
        return {"FINISHED"}


class SIZEPOSE_CLEAN_OT_reset_selected(_PanelOperator, bpy.types.Operator):
    hint_en = "Reset the selected control"
    bl_idname = "sizepose_clean.reset_selected"
    bl_label = "選択ボーンを0°に戻す"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        arm = _find_arm(context)
        if arm is None:
            return {"CANCELLED"}
        reset = list(context.selected_pose_bones or [])
        # Include offsets introduced by FK matching when clearing an IK handle.
        for pb in tuple(reset):
            extras = ()
            if pb.name.startswith("ctrl_hand_ik."):
                extras = ("forearm_twist", "hand", "ctrl_pole_elbow", "clavicle", "scapula")
            elif pb.name.startswith("ctrl_foot_ik."):
                extras = ("mch_talo_target", "mch_sub_target", "mch_mid_target", "ctrl_pole_knee")
            reset.extend(arm.pose.bones[name + pb.name[-2:]] for name in extras)
        for pb in reset:
            pb.location = (0.0, 0.0, 0.0)
            pb.rotation_euler = (0.0, 0.0, 0.0)
            pb.rotation_quaternion = (1.0, 0.0, 0.0, 0.0)
        arm.update_tag(refresh={"DATA"})
        context.view_layer.update()
        return {"FINISHED"}


class SIZEPOSE_CLEAN_OT_toggle_hand_space(_PanelOperator, bpy.types.Operator):
    hint_en = "Switch between following the torso and staying in world space"
    bl_idname = "sizepose_clean.toggle_hand_space"
    bl_label = "手の追従切替 (胴体/空間)"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        arm = _find_arm(context)
        if arm is None:
            return {"CANCELLED"}
        pb = arm.pose.bones.get("mch_hand_space")
        if pb is None:
            return {"CANCELLED"}
        c = pb.constraints.get("IK_Hand_Follow_Torso")
        if c is None:
            return {"CANCELLED"}
        hands = [arm.pose.bones["ctrl_hand_ik" + side] for side in (".L", ".R")]
        positions = [pb.head.copy() for pb in hands]
        cur = c.influence > 0.5
        c.influence = 0.0 if cur else 1.0
        arm["hands_follow_torso"] = not cur
        context.view_layer.update()
        for pb, pos in zip(hands, positions):
            _move_to(pb, pos)
        arm.update_tag(refresh={"DATA"})
        context.view_layer.update()
        return {"FINISHED"}


def _local(arm, pb):
    return arm.convert_space(pose_bone=pb, matrix=pb.matrix,
                             from_space="POSE", to_space="LOCAL").to_euler(pb.rotation_mode)


def _move_to(pb, position):
    # Only move the control. Hand rotation is a *local* wrist offset.
    world = pb.matrix.copy()
    world.translation = position
    pb.matrix = world


def _compensate(arm, targets):
    """Cancel the change in additive shoulder or wrist inputs in local space."""
    update = bpy.context.view_layer.update
    for _ in range(5):
        changed = False
        for name, goal in targets.items():
            pb = arm.pose.bones[name]
            actual = _local(arm, pb)
            for i in range(3):
                error = math.remainder(goal[i] - actual[i], math.tau)
                if abs(error) > 1e-6:
                    pb.rotation_euler[i] += error
                    changed = True
        if not changed:
            break
        update()


def _match_pole(root, end, pole, desired):
    # Rotate the existing pole about the root-to-target axis. Measuring the
    # upper bone frame also works when the limb is nearly straight.
    axis = (end - root.head).normalized()
    if axis.length < .5:
        return
    def project(v):
        return (v - axis * v.dot(axis)).normalized()
    target = project(desired.col[0].xyz)
    for _ in range(3):
        current = project(root.x_axis)
        angle = math.atan2(axis.dot(current.cross(target)), current.dot(target))
        if abs(angle) < 1e-5:
            break
        offset = pole.head - root.head
        _move_to(pole, root.head + Quaternion(axis, angle) @ offset)
        bpy.context.view_layer.update()


def _match_ik(arm, side, arms, saved, local):
    bones = arm.pose.bones
    update = bpy.context.view_layer.update
    def bone(name):
        return bones[name + side]
    root = bone("ik_upper_arm" if arms else "ik_thigh")
    end = bone("hand" if arms else "ankle")
    ctrl = bone("ctrl_hand_ik" if arms else "ctrl_foot_ik")
    pole = bone("ctrl_pole_elbow" if arms else "ctrl_pole_knee")
    goal = saved[end.name].translation
    # Returning without editing must not move an out-of-reach IK target.
    moved = (end.head - goal).length > .00005
    if arms:
        if moved:
            _move_to(ctrl, goal)
            update()
            _compensate(arm, {n + side: local[n + side] for n in ("clavicle", "scapula")})
        _compensate(arm, {n + side: local[n + side] for n in ("forearm_twist", "hand")})
    else:
        ankle = bone("mch_ankle_target")
        mid = bone("midfoot")
        foot_changed = any(saved[bone(n).name].to_quaternion().rotation_difference(
            bone(n).matrix.to_quaternion()).angle > 1e-5 for n in ("ankle", "foot", "midfoot"))
        if moved or foot_changed:
            # Preserve the active heel pivot and the three independent foot axes.
            change = saved[mid.name].to_3x3() @ mid.matrix.to_3x3().inverted()
            mat = (change @ ctrl.matrix.to_3x3()).to_4x4()
            mat.translation = goal + change @ (ctrl.head - ankle.head)
            ctrl.matrix = mat
            update()
            for name, target in (("ankle", "talo"), ("foot", "sub"), ("midfoot", "mid")):
                pb = bone("mch_" + target + "_target")
                pb.rotation_euler = arm.convert_space(
                    pose_bone=pb, matrix=saved[name + side],
                    from_space="POSE", to_space="LOCAL").to_euler("XYZ")
            update()
    _match_pole(root, goal, pole, saved[root.name if arms else "thigh" + side])


def _switch_limb(arm, arms, fk):
    bones = arm.pose.bones
    update = bpy.context.view_layer.update
    update()
    chain = ("ik_upper_arm", "ik_forearm", "forearm_twist", "hand") if arms else (
        "thigh", "shin", "ankle", "foot", "midfoot")
    controls = ("ctrl_hand_ik", "ctrl_pole_elbow") if arms else ("ctrl_foot_ik", "ctrl_pole_knee")
    sides = (".L", ".R")
    names = [n + side for side in sides for n in chain]
    active = arm.data.bones.active
    selected = active.name if active else ""
    saved = {n: bones[n].matrix.copy() for n in names}
    local = {n: _local(arm, bones[n]) for n in names}
    if arms:
        for side in sides:
            for n in ("clavicle", "scapula"):
                local[n + side] = _local(arm, bones[n + side])
    arm["arms_fk_mode" if arms else "legs_fk_mode"] = fk
    for n in names:
        pb = bones[n]
        for c in pb.constraints:
            if c.name.startswith("IK_"):
                c.mute = fk
            elif c.name == "SP_FK_Hinge":
                c.mute = not (fk and arm["joint_limits_on"])
        pb.rotation_euler = local[n] if fk else (0, 0, 0)
    for side in sides:
        for name in controls:
            pb = bones[name + side]
            (pb if hasattr(pb, "hide") else pb.bone).hide = fk
    arm.data.collections["FK Arms" if arms else "FK Legs"].is_visible = fk
    arm.update_tag(refresh={"DATA"})
    update()
    if not fk:
        for side in sides:
            _match_ik(arm, side, arms, saved, local)
    if selected in names or selected[:-2] in controls:
        target = ("hand" if arms else "ankle") if fk else controls[0]
        bpy.ops.sizepose_clean.select_ctrl(bone_name=target + selected[-2:], allow_move=not fk)


class SIZEPOSE_CLEAN_OT_toggle_limb_mode(_PanelOperator, bpy.types.Operator):
    hint_en = "Switch between IK and FK while keeping the current pose"
    bl_idname = "sizepose_clean.toggle_limb_mode"
    bl_label = "腕・脚の操作を切替"
    bl_description = "現在の姿勢を引き継いで、先端を動かすIKと関節を回すFKを切り替えます"
    bl_options = {"REGISTER", "UNDO"}

    limb: bpy.props.StringProperty(default="arms")

    def execute(self, context):
        arm = _find_arm(context)
        if arm is None:
            return {"CANCELLED"}
        _switch_limb(arm, self.limb == "arms", not arm[self.limb + "_fk_mode"])
        return {"FINISHED"}


class SIZEPOSE_CLEAN_OT_toggle_digits(_PanelOperator, bpy.types.Operator):
    hint_en = "Show or hide finger and toe controls"
    bl_idname = "sizepose_clean.toggle_digits"
    bl_label = "指・足指ボーン表示切替"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        arm = _find_arm(context)
        if arm is None:
            return {"CANCELLED"}
        c_f = arm.data.collections.get("Fingers (10)")
        c_t = arm.data.collections.get("Toes (10)")
        cur = bool(c_f.is_visible) if c_f else True
        if c_f:
            c_f.is_visible = not cur
        if c_t:
            c_t.is_visible = not cur
        active = arm.data.bones.active
        if cur and active and any(c in (c_t, c_f) for c in active.collections):
            name = "ctrl_foot_ik" if active.name.startswith("toe_") else "ctrl_hand_ik"
            bpy.ops.sizepose_clean.select_ctrl(bone_name=name + active.name[-2:])
        return {"FINISHED"}


class SIZEPOSE_CLEAN_OT_toggle_auto_shoulder(_PanelOperator, bpy.types.Operator):
    hint_en = "Toggle automatic shoulder motion"
    bl_idname = "sizepose_clean.toggle_auto_shoulder"
    bl_label = "肩・鎖骨・肩甲骨の自動連動切替"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        arm = _find_arm(context)
        if arm is None:
            return {"CANCELLED"}
        cur = bool(arm.get("auto_shoulder_on", True))
        nxt = not cur
        arm["auto_shoulder_on"] = nxt
        for pb in arm.pose.bones:
            for c in pb.constraints:
                if c.name.startswith(("SP_AutoClav_", "SP_AutoScap_")):
                    c.mute = not nxt
        arm.update_tag(refresh={"DATA"})
        context.view_layer.update()
        return {"FINISHED"}


class SIZEPOSE_CLEAN_OT_toggle_limits(_PanelOperator, bpy.types.Operator):
    hint_en = "Toggle joint limits to prevent backward bending"
    bl_idname = "sizepose_clean.toggle_limits"
    bl_label = "逆折れ防止リミット切替"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        arm = _find_arm(context)
        if arm is None:
            return {"CANCELLED"}
        cur = bool(arm.get("joint_limits_on", True))
        nxt = not cur
        arm["joint_limits_on"] = nxt
        for pb in arm.pose.bones:
            if pb.name.startswith(("ik_forearm.", "ik_shin.")):
                pb.use_ik_limit_x = nxt
            for c in pb.constraints:
                if c.name == "SP_FK_Hinge":
                    fk = arm["arms_fk_mode" if pb.name.startswith("ik_") else "legs_fk_mode"]
                    c.mute = not (nxt and fk)
                if c.name == "SP_Limit_Rot":
                    c.mute = not nxt
        arm.update_tag(refresh={"DATA"})
        context.view_layer.update()
        return {"FINISHED"}


SPINE_CONTROLS = {"ctrl_chest": "背骨全体", "ctrl_lumbar": "腰椎", "ctrl_thorax": "胸椎"}


class SIZEPOSE_CLEAN_OT_spine(_PanelOperator, bpy.types.Operator):
    hint_en = "Adjust by 5 degrees per click. Hold Shift for 1 degree."
    bl_idname = "sizepose_clean.spine"
    bl_label = "背骨の調整"
    bl_description = "選択した範囲を5度ずつ調整します。Shiftを押しながらクリックすると1度ずつ動きます"
    bl_options = {"UNDO"}

    axis: bpy.props.IntProperty(default=-1, min=-1, max=2)
    step: bpy.props.IntProperty(default=0, min=-1, max=1)

    def invoke(self, context, event):
        return self.apply_rotation(context, 1 if event.shift else 5)

    def execute(self, context):
        return self.apply_rotation(context, 5)

    def apply_rotation(self, context, degrees):
        arm = _find_arm(context)
        if not arm:
            return {"CANCELLED"}
        if self.axis < 0:
            for name in SPINE_CONTROLS:
                arm.pose.bones[name].rotation_euler.zero()
        else:
            active = arm.data.bones.active
            if not active or active.name not in SPINE_CONTROLS:
                return {"CANCELLED"}
            rotation = arm.pose.bones[active.name].rotation_euler
            if self.step:
                rotation[self.axis] += math.radians(degrees * self.step)
            else:
                rotation[self.axis] = 0
        context.view_layer.update()
        return {"FINISHED"}


_EN = {
    "Size Pose アーマチュアを選択してください": "Select the Size Pose rig",
    "背骨全体": "Spine", "腰椎": "Lumbar", "胸椎": "Thoracic",
    "反る": "Back", "曲げる": "Fwd", "前後": "Bend", "ひねり": "Twist", "側屈": "Side",
    "右": "Right", "左": "Left", "選択を戻す": "Reset Part", "背骨をリセット": "Reset Spine",
    "腕": "Arms", "脚": "Legs", "FK・回転": "FK", "IK・移動": "IK",
    "肩": "Shoulder", "頭": "Head", "上腕": "Upper Arm", "肘": "Elbow", "前腕ひねり": "Arm Twist",
    "手": "Hand", "骨盤": "Pelvis", "もも": "Thigh", "膝": "Knee", "足": "Foot",
    "全体": "Root", "足の傾き": "Foot Tilt", "足の甲": "Midfoot",
    "G 移動    R 回転": "G  Move    R  Rotate", "R 回転": "R  Rotate",
    "肘の向き": "Elbow Swivel", "膝の向き": "Knee Swivel",
    "肘を曲げる": "Elbow Bend", "膝を曲げる": "Knee Bend", "手首の曲げ": "Wrist Bend",
    "前腕のひねり": "Forearm Twist", "手首の傾き": "Wrist Tilt", "上げ下げ": "Raise / Lower",
    "足首の曲げ": "Ankle Bend", "足の甲の曲げ": "Midfoot Bend", "足先の向き": "Foot Turn",
    "うなずき": "Nod", "左右向き": "Turn", "首かしげ": "Head Tilt",
    "骨盤の前後傾": "Pelvis Pitch", "骨盤のひねり": "Pelvis Twist", "骨盤の傾き": "Pelvis Tilt",
    "回転 X": "Rotate X", "回転 Y": "Rotate Y", "回転 Z": "Rotate Z",
    "選択部位を戻す": "Reset Selected", "握り": "Grip", "かかと": "Heel Raise",
    "指・足指": "Digits", "逆折れ防止": "Limits",
    "手の位置   胴体に追従": "Hands Follow Torso", "手の位置   空間に固定": "Hands Fixed in Space",
    "肘・膝の向きと肩の連動": "Elbows, Knees & Shoulders",
    "3Dポールを表示": "Show Pole Controls", "肩の自動連動": "Auto Shoulders",
    "ポーズ見本": "Pose Presets", "全身に適用し、腕と脚をIKに切替": "Full body · switches to IK",
    "万歳": "Arms Up", "しゃがむ": "Squat", "つま先立ち": "Tiptoe", "つま先しゃがみ": "Toe Squat",
    "拳とパー": "Fist / Open", "指差し": "Point", "足首の底屈": "Point Foot", "足首の背屈": "Flex Foot",
    "全身を初期姿勢に戻す": "Reset Full Pose",
}


def _draw_spine(box, pb, tr):
    hint = "   ±5°   Shift ±1°"
    box.label(text=tr(SPINE_CONTROLS[pb.name]) + hint, translate=False)
    for axis, (negative, label, positive) in enumerate((
        ("反る", "前後", "曲げる"), ("右", "ひねり", "左"), ("左", "側屈", "右"),
    )):
        row = box.row(align=True)
        for step, title in ((-1, negative), (0, label), (1, positive)):
            if step == 0:
                row.prop(pb, "rotation_euler", index=axis, text=tr(title), translate=False)
            else:
                col = row.column(align=True)
                col.ui_units_x = 2.6
                op = col.operator("sizepose_clean.spine", text=tr(title), translate=False)
                op.axis = axis
                op.step = step
    row = box.row(align=True)
    row.operator("sizepose_clean.reset_selected", text=tr("選択を戻す"), translate=False)
    row.operator("sizepose_clean.spine", text=tr("背骨をリセット"), translate=False).axis = -1


class SIZEPOSE_CLEAN_PT_panel(bpy.types.Panel):
    bl_label = "Size Pose"
    bl_idname = "SIZEPOSE_CLEAN_PT_panel"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "Size Pose"

    def draw(self, context):
        layout = self.layout
        lang = _language(context)
        english = lang == "EN"

        def tr(text):
            return _EN[text] if english else text

        def sided(side, title):
            if english:
                return ("R " if side == "右" else "L ") + tr(title)
            return side + title

        row = layout.row(align=True)
        for code, name in (("JA", "日本語"), ("EN", "English")):
            row.operator("sizepose_clean.language", text=name, translate=False,
                         depress=lang == code).language = code
        arm = _find_arm(context)
        if arm is None:
            layout.label(text=tr("Size Pose アーマチュアを選択してください"), translate=False)
            return

        arms_fk, legs_fk = arm["arms_fk_mode"], arm["legs_fk_mode"]
        active = arm.data.bones.active
        selected = active.name if active else ""
        row = layout.row(align=True)
        for key, title, fk in (("arms", "腕", arms_fk), ("legs", "脚", legs_fk)):
            label = "FK・回転" if fk else "IK・移動"
            row.operator("sizepose_clean.toggle_limb_mode", text=f"{tr(title)}  {tr(label)}", translate=False,
                         depress=fk).limb = key

        def pick(row, title, name):
            op = row.operator("sizepose_clean.select_ctrl", text=title, translate=False, depress=selected == name)
            op.bone_name = name
            op.allow_move = name.startswith(("ctrl_hand_", "ctrl_foot_", "ctrl_pole_",
                                             "ctrl_root", "ctrl_pelvis"))

        grid = layout.box().column(align=True)
        grid.scale_y = 1.15
        def pair(label, bone, middle=None):
            row = grid.row(align=True)
            pick(row, sided("右", label), bone + ".R")
            if middle:
                pick(row, tr(middle[0]), middle[1])
            pick(row, sided("左", label), bone + ".L")
        pair("肩", "ctrl_shoulder", ("頭", "ctrl_head"))
        row = grid.row(align=True)
        for name, title in SPINE_CONTROLS.items():
            pick(row, tr(title), name)
        if arms_fk:
            pair("上腕", "ik_upper_arm")
            pair("肘", "ik_forearm")
            pair("前腕ひねり", "forearm_twist")
        pair("手", "hand" if arms_fk else "ctrl_hand_ik", ("骨盤", "ctrl_pelvis"))
        if legs_fk:
            pair("もも", "thigh")
            pair("膝", "shin")
        pair("足", "ankle" if legs_fk else "ctrl_foot_ik", ("全体", "ctrl_root"))
        if legs_fk:
            pair("足の傾き", "foot")
            pair("足の甲", "midfoot")

        def slider(box, key, title):
            box.prop(arm, '["' + key + '"]', text=title, translate=False, slider=True)
        pb = arm.pose.bones.get(selected)
        if selected in SPINE_CONTROLS:
            _draw_spine(layout.box(), pb, tr)
        elif pb and pb in (getattr(context, "selected_pose_bones", None) or ()):
            box = layout.box()
            move = not all(pb.lock_location)
            box.label(text=tr("G 移動    R 回転" if move else "R 回転"), translate=False, icon="ORIENTATION_LOCAL")
            if selected.startswith(("ctrl_hand_ik.", "ctrl_foot_ik.")):
                key = "elbow_swivel_" if "hand" in selected else "knee_swivel_"
                slider(box, key + selected[-1], tr("肘の向き" if "hand" in selected else "膝の向き"))
            labels = {
                "ik_forearm": ("肘を曲げる", "", ""), "shin": ("膝を曲げる", "", ""),
                "ctrl_hand_ik": ("手首の曲げ", "前腕のひねり", "手首の傾き"),
                "ctrl_shoulder": ("前後", "ひねり", "上げ下げ"),
                "forearm_twist": ("", "前腕のひねり", ""),
                "ankle": ("足首の曲げ", "", ""),
                "midfoot": ("足の甲の曲げ", "", ""),
                "foot": ("", "足の傾き", "足先の向き"),
                "ctrl_head": ("うなずき", "左右向き", "首かしげ"),
                "ctrl_pelvis": ("骨盤の前後傾", "骨盤のひねり", "骨盤の傾き"),
            }.get(selected.split(".")[0], ("回転 X", "回転 Y", "回転 Z"))
            if pb.rotation_mode in {"XYZ", "ZYX"}:
                col = box.column(align=True)
                for i, label in enumerate(labels):
                    if label and not pb.lock_rotation[i]:
                        col.prop(pb, "rotation_euler", index=i, text=tr(label), translate=False)
            box.operator("sizepose_clean.reset_selected", text=tr("選択部位を戻す"), translate=False, icon="LOOP_BACK")

        col = layout.column(align=True)
        for key, title in (("hand_grip", "握り"), ("heel_raise", "かかと")):
            if key == "heel_raise" and legs_fk:
                continue
            for side, label in (("R", "右"), ("L", "左")):
                slider(col, key + "_" + side, sided(label, title))
        digits = arm.data.collections["Fingers (10)"].is_visible
        row = layout.row(align=True)
        row.operator("sizepose_clean.toggle_digits", text=tr("指・足指"), translate=False, depress=digits,
                     icon="HIDE_OFF" if digits else "HIDE_ON")
        row.operator("sizepose_clean.toggle_limits", text=tr("逆折れ防止"), translate=False,
                     depress=bool(arm["joint_limits_on"]))
        if not arms_fk:
            follow = arm["hands_follow_torso"]
            layout.operator("sizepose_clean.toggle_hand_space",
                            text=tr("手の位置   胴体に追従" if follow else "手の位置   空間に固定"), translate=False,
                            icon="LINKED" if follow else "UNLINKED")

        def fold(key, label):
            header, body = layout.panel("sizepose_clean_" + key, default_closed=True)
            header.label(text=tr(label), translate=False)
            return body
        extra = fold("extra", "肘・膝の向きと肩の連動")
        if extra:
            for key, label, fk in (("elbow", "肘", arms_fk), ("knee", "膝", legs_fk)):
                if not fk:
                    for side, title in (("R", "右"), ("L", "左")):
                        slider(extra, key + "_swivel_" + side, sided(title, label + "の向き"))
            if not (arms_fk and legs_fk):
                extra.operator("sizepose_clean.toggle_poles", text=tr("3Dポールを表示"), translate=False,
                               depress=arm.data.collections["Poles (Optional)"].is_visible)
            extra.operator("sizepose_clean.toggle_auto_shoulder", text=tr("肩の自動連動"), translate=False,
                           depress=bool(arm["auto_shoulder_on"]))
        presets = fold("presets", "ポーズ見本")
        if presets:
            presets.label(text=tr("全身に適用し、腕と脚をIKに切替"), translate=False)
            buttons = presets.grid_flow(columns=2, even_columns=True, align=True)
            for name, label in (("arms_overhead", "万歳"), ("squat", "しゃがむ"),
                                ("tiptoe", "つま先立ち"), ("tiptoe_squat", "つま先しゃがみ"),
                                ("hands_grip", "拳とパー"), ("hands_point", "指差し"),
                                ("ankle_plantar", "足首の底屈"), ("ankle_dorsi", "足首の背屈"),
                                ("ankle_tilt", "足の傾き")):
                buttons.operator("sizepose_clean.test_pose", text=tr(label), translate=False).preset = name
        layout.operator("sizepose_clean.test_pose", text=tr("全身を初期姿勢に戻す"), translate=False, icon="LOOP_BACK").preset = "reset"


def _show_sidebar():
    # Categories are available only after Blender has drawn the region once.
    window = bpy.context.window
    if not window or _find_arm(bpy.context) is None:
        return
    for area in window.screen.areas:
        if area.type == "VIEW_3D" and area.spaces.active.show_region_ui:
            region = next((r for r in area.regions if r.type == "UI"), None)
            if region and hasattr(region, "active_panel_category"):
                with bpy.context.temp_override(window=window, area=area, region=region):
                    region.active_panel_category = "Size Pose"
                    area.tag_redraw()


def register():
    bpy.utils.register_class(SIZEPOSE_CLEAN_OT_select_ctrl)
    bpy.utils.register_class(SIZEPOSE_CLEAN_OT_toggle_poles)
    bpy.utils.register_class(SIZEPOSE_CLEAN_OT_test_pose)
    bpy.utils.register_class(SIZEPOSE_CLEAN_OT_reset_selected)
    bpy.utils.register_class(SIZEPOSE_CLEAN_OT_toggle_hand_space)
    bpy.utils.register_class(SIZEPOSE_CLEAN_OT_toggle_limb_mode)
    bpy.utils.register_class(SIZEPOSE_CLEAN_OT_toggle_digits)
    bpy.utils.register_class(SIZEPOSE_CLEAN_OT_toggle_auto_shoulder)
    bpy.utils.register_class(SIZEPOSE_CLEAN_OT_toggle_limits)
    bpy.utils.register_class(SIZEPOSE_CLEAN_OT_spine)
    bpy.utils.register_class(SIZEPOSE_CLEAN_OT_language)
    bpy.utils.register_class(SIZEPOSE_CLEAN_PT_panel)
    if not bpy.app.background:
        bpy.app.timers.register(_show_sidebar, first_interval=.6)


def unregister():
    bpy.utils.unregister_class(SIZEPOSE_CLEAN_PT_panel)
    bpy.utils.unregister_class(SIZEPOSE_CLEAN_OT_spine)
    bpy.utils.unregister_class(SIZEPOSE_CLEAN_OT_toggle_limits)
    bpy.utils.unregister_class(SIZEPOSE_CLEAN_OT_toggle_auto_shoulder)
    bpy.utils.unregister_class(SIZEPOSE_CLEAN_OT_toggle_digits)
    bpy.utils.unregister_class(SIZEPOSE_CLEAN_OT_toggle_limb_mode)
    bpy.utils.unregister_class(SIZEPOSE_CLEAN_OT_toggle_hand_space)
    bpy.utils.unregister_class(SIZEPOSE_CLEAN_OT_reset_selected)
    bpy.utils.unregister_class(SIZEPOSE_CLEAN_OT_test_pose)
    bpy.utils.unregister_class(SIZEPOSE_CLEAN_OT_toggle_poles)
    bpy.utils.unregister_class(SIZEPOSE_CLEAN_OT_select_ctrl)
    bpy.utils.unregister_class(SIZEPOSE_CLEAN_OT_language)


if __name__ == "__main__":
    try:
        unregister()
    except (RuntimeError, ValueError, TypeError):
        pass
    register()
