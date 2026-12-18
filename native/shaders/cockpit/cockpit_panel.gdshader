shader_type spatial;
render_mode blend_mix, depth_draw_opaque, cull_back, diffuse_burley, specular_schlick_ggx;

// Physically-based aviation instrument panel shader:
// Combines live 2D SubViewport panel art with powder-coat/enamel micro-grain normal mapping,
// per-pixel roughness differentiation (painted metal vs instrument glass/screens),
// glare-shield overhang ambient occlusion, subtle finger-wear, and dynamic night backlighting.

uniform sampler2D panel_tex : source_color, filter_linear_mipmap_anisotropic;
uniform sampler2D grain_tex : filter_linear_mipmap, repeat_enable;
uniform vec2 grain_scale = vec2(26.0, 14.0);
uniform float grain_strength = 0.55;
uniform float base_roughness = 0.64;
uniform float base_metallic = 0.14;
uniform float top_shadow = 0.36;
uniform float edge_ao = 0.18;
uniform float emission_base = 0.24;
uniform float backlight_energy = 0.0;
uniform vec3 backlight_tint : source_color = vec3(1.0, 0.86, 0.65);

void fragment() {
	vec4 tex = texture(panel_tex, UV);
	vec3 col = tex.rgb;

	// Detect bright luminous markings / active glass MFD / annunciator pixels vs matte painted panel
	float luma = dot(col, vec3(0.299, 0.587, 0.114));
	float maxc = max(col.r, max(col.g, col.b));
	float minc = min(col.r, min(col.g, col.b));
	float sat = (maxc - minc) / max(maxc, 0.001);
	// Bright or saturated pixels (legends, dial ticks, glowing displays, active annunciators)
	float lit_mask = smoothstep(0.26, 0.58, maxc) * (0.55 + 0.45 * smoothstep(0.08, 0.35, sat));
	// Very dark pixels (recessed dial wells, off LCD glass, bezel shadows)
	float dark_glass = 1.0 - smoothstep(0.04, 0.16, maxc);

	// Procedural crinkle / hammered-enamel bump from seamless grain texture
	vec2 guv = UV * grain_scale;
	float h0 = texture(grain_tex, guv).r;
	float hx = texture(grain_tex, guv + vec2(0.004, 0.0)).r;
	float hy = texture(grain_tex, guv + vec2(0.0, 0.004)).r;
	float paint_mask = clamp(1.0 - dark_glass * 0.85 - lit_mask * 0.55, 0.0, 1.0);
	vec3 n_detail = normalize(vec3((h0 - hx) * grain_strength * 6.5 * paint_mask,
	                               (h0 - hy) * grain_strength * 6.5 * paint_mask, 1.0));
	NORMAL_MAP = n_detail * 0.5 + 0.5;
	NORMAL_MAP_DEPTH = 0.85;

	// Subtle glare-shield overhang shadow at top of panel + soft perimeter housing AO
	float top_ao = mix(1.0 - top_shadow, 1.0, smoothstep(0.0, 0.22, UV.y));
	float sx = min(UV.x, 1.0 - UV.x);
	float sy = min(UV.y, 1.0 - UV.y);
	float border_ao = mix(1.0 - edge_ao, 1.0, smoothstep(0.0, 0.06, min(sx, sy)));
	float ao = top_ao * border_ao;

	// Micro tonal variation on painted metal (prevents flat solid-fill look)
	float micro = (h0 - 0.5) * 0.075 * paint_mask;
	vec3 shaded_col = clamp(col + vec3(micro), vec3(0.0), vec3(1.0)) * mix(1.0, ao, paint_mask * 0.85 + 0.15);

	// Subtle studio Fresnel grazing sheen on recessed dial glass & smooth painted bevels
	float ndv = clamp(dot(normalize(NORMAL), normalize(VIEW)), 0.0, 1.0);
	float fres = pow(1.0 - ndv, 4.0);

	ALBEDO = shaded_col;
	// Anti-reflective instrument glass vs matte powder-coat panel (prevents point-light glare washout)
	ROUGHNESS = clamp(mix(base_roughness + (h0 - 0.5) * 0.12, 0.32, dark_glass * 0.60) - fres * 0.05, 0.22, 0.94);
	METALLIC = base_metallic * paint_mask;
	SPECULAR = mix(0.32, 0.50, dark_glass);
	AO = ao;

	// Crisp self-illumination for active screens, warning lamps, dial legends & night backlighting
	vec3 em_base = col * (emission_base * (0.28 + 1.05 * lit_mask));
	vec3 em_back = col * backlight_tint * backlight_energy * (0.14 + 1.15 * lit_mask);
	EMISSION = em_base + em_back;
}
