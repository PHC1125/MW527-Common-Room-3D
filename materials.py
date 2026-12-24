import bpy


def _new_principled(name):
    """Create a fresh material using ONLY a Principled BSDF connected to Material Output."""
    if name in bpy.data.materials:
        bpy.data.materials.remove(bpy.data.materials[name], do_unlink=True)
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (600, 0)
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (250, 0)
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat, nt, bsdf


def _set_input(bsdf, name, value):
    if name in bsdf.inputs:
        bsdf.inputs[name].default_value = value


def _mix_rgba(nt, loc=(0, 0), blend_type='MIX'):
    m = nt.nodes.new("ShaderNodeMix")
    m.data_type = 'RGBA'
    m.blend_type = blend_type
    m.location = loc
    fac = next(s for s in m.inputs if s.name == "Factor" and s.type == 'VALUE')
    a = next(s for s in m.inputs if s.name == "A" and s.type == 'RGBA')
    b = next(s for s in m.inputs if s.name == "B" and s.type == 'RGBA')
    res = next(s for s in m.outputs if s.name == "Result" and s.type == 'RGBA')
    return m, fac, a, b, res


def _tex_mapped(nt, image, scale=(1.0, 1.0, 1.0), loc=(-380, 100)):
    uv = nt.nodes.new("ShaderNodeUVMap")
    uv.uv_map = "UVMap"
    uv.location = (loc[0] - 340, loc[1])
    mapping = nt.nodes.new("ShaderNodeMapping")
    mapping.location = (loc[0] - 180, loc[1])
    mapping.inputs["Scale"].default_value = scale
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = image
    tex.location = loc
    nt.links.new(uv.outputs["UV"], mapping.inputs["Vector"])
    nt.links.new(mapping.outputs["Vector"], tex.inputs["Vector"])
    return tex


def build_all_materials(textures):
    """Build all MW 527 Common Room materials strictly with Principled BSDF."""
    mats = {}

    # ------------------------------------------------------------------
    # 1. FLOOR: Light-grey speckled terrazzo/vinyl tile (matching MW 550)
    # ------------------------------------------------------------------
    mat, nt, bsdf = _new_principled("Mat_Floor_Terrazzo")
    tex = _tex_mapped(nt, textures["terrazzo_albedo"], scale=(3.6, 3.9, 1.0), loc=(-320, 120))
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    _set_input(bsdf, "Roughness", 0.20)
    _set_input(bsdf, "Specular IOR Level", 0.55)
    _set_input(bsdf, "Coat Weight", 0.30)
    _set_input(bsdf, "Coat Roughness", 0.14)
    mats["floor"] = mat

    # ------------------------------------------------------------------
    # 2. WALLS, SOFFITS & BASEBOARD
    # ------------------------------------------------------------------
    mat, nt, bsdf = _new_principled("Mat_Wall_Cream")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    tc.location = (-780, 0)
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.location = (-560, 100)
    noise.inputs["Scale"].default_value = 3.2
    noise.inputs["Detail"].default_value = 5.0
    nt.links.new(tc.outputs["Object"], noise.inputs["Vector"])
    _, fac, a, b, res = _mix_rgba(nt, (-260, 120), 'MIX')
    a.default_value = (0.64, 0.56, 0.46, 1.0)
    b.default_value = (0.68, 0.60, 0.50, 1.0)
    nt.links.new(noise.outputs["Fac"], fac)
    nt.links.new(res, bsdf.inputs["Base Color"])
    _set_input(bsdf, "Roughness", 0.78)
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.025
    bump.inputs["Distance"].default_value = 0.002
    nt.links.new(noise.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    mats["wall_cream"] = mat

    mat, nt, bsdf = _new_principled("Mat_Baseboard_Dark")
    _set_input(bsdf, "Base Color", (0.045, 0.036, 0.030, 1.0))
    _set_input(bsdf, "Roughness", 0.42)
    mats["baseboard"] = mat

    # ------------------------------------------------------------------
    # 3. CEILING, T-BAR GRID, TROFFERS & MEP
    # ------------------------------------------------------------------
    mat, nt, bsdf = _new_principled("Mat_Ceiling_Tile")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    tc.location = (-740, 0)
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.location = (-520, 60)
    noise.inputs["Scale"].default_value = 95.0
    noise.inputs["Detail"].default_value = 6.0
    nt.links.new(tc.outputs["Object"], noise.inputs["Vector"])
    _, fac, a, b, res = _mix_rgba(nt, (-240, 80), 'MIX')
    a.default_value = (0.60, 0.60, 0.58, 1.0)
    b.default_value = (0.66, 0.66, 0.64, 1.0)
    nt.links.new(noise.outputs["Fac"], fac)
    nt.links.new(res, bsdf.inputs["Base Color"])
    _set_input(bsdf, "Roughness", 0.88)
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.06
    bump.inputs["Distance"].default_value = 0.003
    nt.links.new(noise.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    mats["ceiling_tile"] = mat

    mat, nt, bsdf = _new_principled("Mat_Ceiling_Grid")
    _set_input(bsdf, "Base Color", (0.78, 0.79, 0.78, 1.0))
    _set_input(bsdf, "Roughness", 0.40)
    _set_input(bsdf, "Metallic", 0.12)
    mats["ceiling_grid"] = mat

    mat, nt, bsdf = _new_principled("Mat_Troffer_Frame")
    _set_input(bsdf, "Base Color", (0.82, 0.83, 0.82, 1.0))
    _set_input(bsdf, "Roughness", 0.30)
    _set_input(bsdf, "Metallic", 0.15)
    mats["troffer_frame"] = mat

    mat, nt, bsdf = _new_principled("Mat_Troffer_Louver")
    _set_input(bsdf, "Base Color", (0.86, 0.88, 0.90, 1.0))
    _set_input(bsdf, "Metallic", 0.90)
    _set_input(bsdf, "Roughness", 0.18)
    mats["troffer_louver"] = mat

    mat, nt, bsdf = _new_principled("Mat_Light_Fluorescent_Emissive")
    _set_input(bsdf, "Base Color", (1.0, 0.99, 0.97, 1.0))
    _set_input(bsdf, "Roughness", 0.12)
    _set_input(bsdf, "Emission Color", (1.0, 0.97, 0.92, 1.0))
    _set_input(bsdf, "Emission Strength", 28.0)
    mats["light_emissive"] = mat

    mat, nt, bsdf = _new_principled("Mat_HVAC_Metal")
    _set_input(bsdf, "Base Color", (0.58, 0.59, 0.58, 1.0))
    _set_input(bsdf, "Metallic", 0.25)
    _set_input(bsdf, "Roughness", 0.42)
    mats["hvac_metal"] = mat

    mat, nt, bsdf = _new_principled("Mat_HVAC_DarkSlot")
    _set_input(bsdf, "Base Color", (0.04, 0.04, 0.045, 1.0))
    _set_input(bsdf, "Roughness", 0.65)
    mats["hvac_dark"] = mat

    mat, nt, bsdf = _new_principled("Mat_Fire_Red")
    _set_input(bsdf, "Base Color", (0.62, 0.03, 0.03, 1.0))
    _set_input(bsdf, "Roughness", 0.24)
    mats["fire_red"] = mat

    # ------------------------------------------------------------------
    # 4. ENTRY DOOR, METALS, SWITCHES & THERMOSTATS
    # ------------------------------------------------------------------
    mat, nt, bsdf = _new_principled("Mat_Door_DarkWood")
    tex = _tex_mapped(nt, textures["dark_wood_door"], scale=(1.0, 1.0, 1.0))
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    _set_input(bsdf, "Roughness", 0.36)
    _set_input(bsdf, "Coat Weight", 0.18)
    _set_input(bsdf, "Coat Roughness", 0.28)
    mats["door_dark_wood"] = mat

    mat, nt, bsdf = _new_principled("Mat_Door_Frame")
    _set_input(bsdf, "Base Color", (0.055, 0.038, 0.030, 1.0))
    _set_input(bsdf, "Roughness", 0.38)
    mats["door_frame"] = mat

    mat, nt, bsdf = _new_principled("Mat_Metal_Chrome")
    _set_input(bsdf, "Base Color", (0.82, 0.84, 0.86, 1.0))
    _set_input(bsdf, "Metallic", 0.96)
    _set_input(bsdf, "Roughness", 0.14)
    mats["chrome"] = mat

    mat, nt, bsdf = _new_principled("Mat_Metal_AlumChannel")
    _set_input(bsdf, "Base Color", (0.58, 0.60, 0.60, 1.0))
    _set_input(bsdf, "Metallic", 0.82)
    _set_input(bsdf, "Roughness", 0.28)
    mats["alum_channel"] = mat

    mat, nt, bsdf = _new_principled("Mat_Plastic_White")
    _set_input(bsdf, "Base Color", (0.86, 0.86, 0.84, 1.0))
    _set_input(bsdf, "Roughness", 0.28)
    mats["plastic_white"] = mat

    mat, nt, bsdf = _new_principled("Mat_Thermostat_Screen")
    _set_input(bsdf, "Base Color", (0.05, 0.06, 0.07, 1.0))
    _set_input(bsdf, "Roughness", 0.18)
    _set_input(bsdf, "Emission Color", (0.18, 0.34, 0.38, 1.0))
    _set_input(bsdf, "Emission Strength", 0.35)
    mats["thermostat_screen"] = mat

    mat, nt, bsdf = _new_principled("Mat_Switch_RedSticker")
    _set_input(bsdf, "Base Color", (0.72, 0.08, 0.08, 1.0))
    _set_input(bsdf, "Roughness", 0.35)
    mats["red_sticker"] = mat

    # ------------------------------------------------------------------
    # 5. GLASS PARTITIONS, BLINDS & ADJACENT BACKDROPS
    # ------------------------------------------------------------------
    mat, nt, bsdf = _new_principled("Glass_FrostedStripes")
    tex = _tex_mapped(nt, textures["frosted_stripes"], scale=(1.0, 1.0, 1.0))
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(tex.outputs["Alpha"], bsdf.inputs["Alpha"])
    _set_input(bsdf, "Roughness", 0.22)
    _set_input(bsdf, "Specular IOR Level", 0.6)
    _set_input(bsdf, "Thin Wall", True)
    mats["glass_frosted"] = mat

    mat, nt, bsdf = _new_principled("Glass_ObsWindow")
    _set_input(bsdf, "Base Color", (0.58, 0.66, 0.64, 1.0))
    _set_input(bsdf, "Roughness", 0.10)
    _set_input(bsdf, "Alpha", 0.36)
    _set_input(bsdf, "Thin Wall", True)
    mats["glass_obs"] = mat

    mat, nt, bsdf = _new_principled("Glass_ObsWindow_Frosted")
    _set_input(bsdf, "Base Color", (0.74, 0.78, 0.77, 1.0))
    _set_input(bsdf, "Roughness", 0.36)
    _set_input(bsdf, "Alpha", 0.68)
    _set_input(bsdf, "Thin Wall", True)
    mats["glass_obs_frosted"] = mat

    mat, nt, bsdf = _new_principled("Glass_SmokedTable")
    _set_input(bsdf, "Base Color", (0.09, 0.08, 0.075, 1.0))
    _set_input(bsdf, "Roughness", 0.06)
    _set_input(bsdf, "Alpha", 0.72)
    _set_input(bsdf, "Coat Weight", 0.65)
    _set_input(bsdf, "Coat Roughness", 0.05)
    mats["glass_smoked"] = mat

    mat, nt, bsdf = _new_principled("Mat_Blind_Teal")
    _set_input(bsdf, "Base Color", (0.34, 0.52, 0.50, 1.0))
    _set_input(bsdf, "Roughness", 0.62)
    mats["blind_teal"] = mat

    mat, nt, bsdf = _new_principled("Mat_Blind_DarkGrey")
    _set_input(bsdf, "Base Color", (0.04, 0.042, 0.045, 1.0))
    _set_input(bsdf, "Roughness", 0.45)
    mats["blind_dark"] = mat

    mat, nt, bsdf = _new_principled("Mat_Adj_CorridorWall")
    _set_input(bsdf, "Base Color", (0.075, 0.10, 0.095, 1.0))
    _set_input(bsdf, "Roughness", 0.82)
    mats["adj_wall"] = mat

    mat, nt, bsdf = _new_principled("Mat_Light_Corridor_Emissive")
    _set_input(bsdf, "Base Color", (0.86, 0.94, 0.92, 1.0))
    _set_input(bsdf, "Emission Color", (0.86, 0.96, 0.94, 1.0))
    _set_input(bsdf, "Emission Strength", 4.2)
    mats["light_corridor"] = mat

    mat, nt, bsdf = _new_principled("Mat_CNY_RedAccent")
    _set_input(bsdf, "Base Color", (0.68, 0.11, 0.09, 1.0))
    _set_input(bsdf, "Roughness", 0.60)
    mats["cny_red"] = mat

    # ------------------------------------------------------------------
    # 6. PANTRY, APPLIANCES & PROPS
    # ------------------------------------------------------------------
    mat, nt, bsdf = _new_principled("Mat_Oak_Cabinet")
    tex = _tex_mapped(nt, textures["light_oak_wood"], scale=(1.0, 1.0, 1.0))
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    _set_input(bsdf, "Roughness", 0.42)
    _set_input(bsdf, "Coat Weight", 0.12)
    _set_input(bsdf, "Coat Roughness", 0.30)
    mats["oak_cabinet"] = mat

    mat, nt, bsdf = _new_principled("Mat_Countertop")
    tex = _tex_mapped(nt, textures["countertop_speckle"], scale=(2.4, 1.2, 1.0))
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    _set_input(bsdf, "Roughness", 0.28)
    _set_input(bsdf, "Coat Weight", 0.18)
    mats["countertop"] = mat

    mat, nt, bsdf = _new_principled("Mat_Stainless_Steel")
    _set_input(bsdf, "Base Color", (0.72, 0.74, 0.75, 1.0))
    _set_input(bsdf, "Metallic", 0.94)
    _set_input(bsdf, "Roughness", 0.24)
    mats["stainless"] = mat

    mat, nt, bsdf = _new_principled("Mat_Fridge_Silver")
    _set_input(bsdf, "Base Color", (0.58, 0.60, 0.62, 1.0))
    _set_input(bsdf, "Metallic", 0.68)
    _set_input(bsdf, "Roughness", 0.30)
    mats["fridge_silver"] = mat

    mat, nt, bsdf = _new_principled("Mat_Dispenser_DarkPanel")
    _set_input(bsdf, "Base Color", (0.08, 0.09, 0.10, 1.0))
    _set_input(bsdf, "Roughness", 0.25)
    mats["dispenser_dark"] = mat

    mat, nt, bsdf = _new_principled("Mat_LED_Red")
    _set_input(bsdf, "Base Color", (0.95, 0.15, 0.12, 1.0))
    _set_input(bsdf, "Emission Color", (1.0, 0.16, 0.12, 1.0))
    _set_input(bsdf, "Emission Strength", 6.0)
    mats["led_red"] = mat

    mat, nt, bsdf = _new_principled("Mat_Microwave_White")
    _set_input(bsdf, "Base Color", (0.86, 0.86, 0.85, 1.0))
    _set_input(bsdf, "Roughness", 0.26)
    mats["microwave_white"] = mat

    mat, nt, bsdf = _new_principled("Mat_Microwave_Glass")
    _set_input(bsdf, "Base Color", (0.025, 0.028, 0.032, 1.0))
    _set_input(bsdf, "Roughness", 0.08)
    _set_input(bsdf, "Coat Weight", 0.7)
    mats["microwave_glass"] = mat

    mat, nt, bsdf = _new_principled("Mat_Towel_Green")
    _set_input(bsdf, "Base Color", (0.06, 0.36, 0.20, 1.0))
    _set_input(bsdf, "Roughness", 0.90)
    mats["towel_green"] = mat

    mat, nt, bsdf = _new_principled("Mat_Towel_Brown")
    _set_input(bsdf, "Base Color", (0.24, 0.11, 0.07, 1.0))
    _set_input(bsdf, "Roughness", 0.90)
    mats["towel_brown"] = mat

    mat, nt, bsdf = _new_principled("Mat_Tap_Blue")
    _set_input(bsdf, "Base Color", (0.06, 0.32, 0.78, 1.0))
    _set_input(bsdf, "Roughness", 0.32)
    mats["tap_blue"] = mat

    mat, nt, bsdf = _new_principled("Mat_TrashBin_Grey")
    _set_input(bsdf, "Base Color", (0.34, 0.36, 0.38, 1.0))
    _set_input(bsdf, "Roughness", 0.42)
    mats["trash_grey"] = mat

    mat, nt, bsdf = _new_principled("Mat_TrashBag_Black")
    _set_input(bsdf, "Base Color", (0.015, 0.015, 0.018, 1.0))
    _set_input(bsdf, "Roughness", 0.24)
    _set_input(bsdf, "Coat Weight", 0.35)
    mats["trash_bag"] = mat

    mat, nt, bsdf = _new_principled("Mat_Trash_PushLabel")
    tex = _tex_mapped(nt, textures["trash_push_label"], scale=(1.0, 1.0, 1.0))
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    _set_input(bsdf, "Roughness", 0.36)
    mats["trash_push_label"] = mat

    mat, nt, bsdf = _new_principled("Mat_Mop_Wood")
    _set_input(bsdf, "Base Color", (0.36, 0.22, 0.12, 1.0))
    _set_input(bsdf, "Roughness", 0.55)
    mats["mop_wood"] = mat

    mat, nt, bsdf = _new_principled("Mat_Mop_String")
    _set_input(bsdf, "Base Color", (0.68, 0.66, 0.60, 1.0))
    _set_input(bsdf, "Roughness", 0.92)
    mats["mop_string"] = mat

    mat, nt, bsdf = _new_principled("Mat_Yellow_WetFloor")
    tex = _tex_mapped(nt, textures["caution_wet_floor"], scale=(1.0, 1.0, 1.0))
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    _set_input(bsdf, "Roughness", 0.34)
    mats["wet_floor"] = mat

    mat, nt, bsdf = _new_principled("Mat_Wood_Cubby")
    tex = _tex_mapped(nt, textures["light_oak_wood"], scale=(1.2, 1.2, 1.0))
    # Slightly warmer honey tone via multiply
    _, fac, a, b, res = _mix_rgba(nt, (-60, 120), 'MULTIPLY')
    fac.default_value = 0.72
    nt.links.new(tex.outputs["Color"], a)
    b.default_value = (0.76, 0.54, 0.34, 1.0)
    nt.links.new(res, bsdf.inputs["Base Color"])
    _set_input(bsdf, "Roughness", 0.44)
    mats["wood_cubby"] = mat

    mat, nt, bsdf = _new_principled("Mat_Bookshelf_CreamOak")
    _set_input(bsdf, "Base Color", (0.70, 0.64, 0.53, 1.0))
    _set_input(bsdf, "Roughness", 0.46)
    mats["bookshelf_oak"] = mat

    # ------------------------------------------------------------------
    # 7. LOUNGE SOFAS, TABLES, DESKS & CHAIRS
    # ------------------------------------------------------------------
    mat, nt, bsdf = _new_principled("Mat_Sofa_Blue")
    tex = _tex_mapped(nt, textures["fabric_blue"], scale=(4.5, 4.5, 1.0))
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    _set_input(bsdf, "Roughness", 0.88)
    _set_input(bsdf, "Sheen Weight", 0.35)
    _set_input(bsdf, "Sheen Roughness", 0.65)
    mats["sofa_blue"] = mat

    mat, nt, bsdf = _new_principled("Mat_Sofa_Pink")
    tex = _tex_mapped(nt, textures["fabric_pink"], scale=(4.5, 4.5, 1.0))
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    _set_input(bsdf, "Roughness", 0.88)
    _set_input(bsdf, "Sheen Weight", 0.32)
    _set_input(bsdf, "Sheen Roughness", 0.65)
    mats["sofa_pink"] = mat

    mat, nt, bsdf = _new_principled("Mat_Sofa_WoodFoot")
    _set_input(bsdf, "Base Color", (0.34, 0.18, 0.08, 1.0))
    _set_input(bsdf, "Roughness", 0.44)
    mats["sofa_foot"] = mat

    mat, nt, bsdf = _new_principled("Mat_CoffeeTable_White")
    _set_input(bsdf, "Base Color", (0.88, 0.87, 0.83, 1.0))
    _set_input(bsdf, "Roughness", 0.28)
    _set_input(bsdf, "Coat Weight", 0.15)
    mats["coffee_white"] = mat

    mat, nt, bsdf = _new_principled("Mat_Table_LightGrey")
    _set_input(bsdf, "Base Color", (0.48, 0.48, 0.47, 1.0))
    _set_input(bsdf, "Roughness", 0.36)
    mats["table_grey"] = mat

    mat, nt, bsdf = _new_principled("Mat_DeskTop_White")
    _set_input(bsdf, "Base Color", (0.72, 0.72, 0.70, 1.0))
    _set_input(bsdf, "Roughness", 0.34)
    mats["desk_white"] = mat

    mat, nt, bsdf = _new_principled("Mat_DeskTop_Grey")
    _set_input(bsdf, "Base Color", (0.54, 0.53, 0.49, 1.0))
    _set_input(bsdf, "Roughness", 0.38)
    mats["desk_grey"] = mat

    mat, nt, bsdf = _new_principled("Mat_Desk_DarkModesty")
    _set_input(bsdf, "Base Color", (0.065, 0.065, 0.062, 1.0))
    _set_input(bsdf, "Roughness", 0.46)
    mats["desk_dark"] = mat

    mat, nt, bsdf = _new_principled("Mat_Desk_LegGrey")
    _set_input(bsdf, "Base Color", (0.30, 0.31, 0.32, 1.0))
    _set_input(bsdf, "Metallic", 0.45)
    _set_input(bsdf, "Roughness", 0.38)
    mats["desk_leg_grey"] = mat

    mat, nt, bsdf = _new_principled("Mat_Chair_BlackLeather")
    _set_input(bsdf, "Base Color", (0.016, 0.016, 0.018, 1.0))
    _set_input(bsdf, "Roughness", 0.34)
    _set_input(bsdf, "Coat Weight", 0.24)
    mats["chair_black"] = mat

    mat, nt, bsdf = _new_principled("Mat_Chair_BrownLeather")
    _set_input(bsdf, "Base Color", (0.088, 0.048, 0.034, 1.0))
    _set_input(bsdf, "Roughness", 0.36)
    _set_input(bsdf, "Coat Weight", 0.20)
    mats["chair_brown"] = mat

    mat, nt, bsdf = _new_principled("Mat_Chair_BlackFrame")
    _set_input(bsdf, "Base Color", (0.04, 0.04, 0.045, 1.0))
    _set_input(bsdf, "Metallic", 0.65)
    _set_input(bsdf, "Roughness", 0.30)
    mats["chair_black_frame"] = mat

    mat, nt, bsdf = _new_principled("Mat_Cup_Beige")
    _set_input(bsdf, "Base Color", (0.76, 0.72, 0.62, 1.0))
    _set_input(bsdf, "Roughness", 0.30)
    mats["cup_beige"] = mat

    mat, nt, bsdf = _new_principled("Mat_Sanitizer_Clear")
    _set_input(bsdf, "Base Color", (0.82, 0.88, 0.90, 1.0))
    _set_input(bsdf, "Roughness", 0.14)
    _set_input(bsdf, "Alpha", 0.65)
    mats["sanitizer"] = mat

    # ------------------------------------------------------------------
    # 8. PRINTED NOTICES
    # ------------------------------------------------------------------
    for key, mat_name in [
        ("notice_switches", "Mat_Notice_Switches"),
        ("notice_fridge", "Mat_Notice_Fridge"),
        ("notice_pantry_1", "Mat_Notice_Pantry_1"),
        ("notice_pantry_2", "Mat_Notice_Pantry_2"),
        ("notice_glass_red", "Mat_Notice_Glass_Red"),
    ]:
        mat, nt, bsdf = _new_principled(mat_name)
        tex = _tex_mapped(nt, textures[key], scale=(1.0, 1.0, 1.0))
        nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
        _set_input(bsdf, "Roughness", 0.50)
        mats[key] = mat

    return mats


def verify_all_principled_bsdf():
    """Verify every material in the .blend uses Principled BSDF and no other BSDF/shader nodes."""
    issues = []
    for mat in bpy.data.materials:
        if not mat.use_nodes or mat.node_tree is None:
            issues.append(f"{mat.name}: use_nodes is False")
            continue
        has_principled = False
        for node in mat.node_tree.nodes:
            if node.type == 'BSDF_PRINCIPLED':
                has_principled = True
            elif node.type in {
                'BSDF_DIFFUSE', 'BSDF_GLOSSY', 'BSDF_GLASS', 'BSDF_REFRACTION',
                'BSDF_TRANSPARENT', 'BSDF_TRANSLUCENT', 'EMISSION', 'MIX_SHADER',
                'ADD_SHADER', 'BSDF_SHEEN', 'BSDF_TOON', 'BSDF_ANISOTROPIC',
                'SUBSURFACE_SCATTERING', 'HOLDOUT', 'BACKGROUND'
            }:
                issues.append(f"{mat.name}: disallowed shader node {node.type}")
        if not has_principled:
            issues.append(f"{mat.name}: missing Principled BSDF")
    return issues
