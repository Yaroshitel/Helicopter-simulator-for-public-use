shader_type spatial;
render_mode blend_mix, depth_draw_opaque, cull_back, diffuse_burley, specular_schlick_ggx;

// Physically-based Western glass & mixed cockpit panel shader (R66, Bell 407, H135, AH-64D, AH-1W).
// Explicit sRGB -> linear classification after source_color decode:
//   - Dial / unlit LCD wells (maxc_lin < 0.005): flat dark well
//   - Matte charcoal/slate krinkle subplates (maxc_lin in [0.007, 0.032]): ~0.72 roughness + krinkle micro-normal
//   - Active MFD/LCD regions (up to 4 normalized UV rects in mfd_rects): driven strictly by mfd_brightness (0.0 unpowered)
//   - Crisp stencil legends & ticks: zero emission floor at cold-and-dark (emission_base = 0.0), calibrated night < 0.85

uniform sampler2D panel_tex : source_color, filter_linear_mipmap_anisotropic;
uniform sampler2D grain_tex : filter_linear_mipmap, repeat_enable;
uniform vec2 grain_scale = vec2(26.0, 14.0);
uniform float grain_strength = 0.55;
uniform float base_roughness = 0.66;
uniform float base_metallic = 0.14;
uniform float top_shadow = 0.34;
uniform float edge_ao = 0.18;
uniform float emission_base = 0.0;
uniform float backlight_energy = 0.0;
uniform vec3 backlight_tint : source_color = vec3(0.95, 0.97, 1.0);
uniform float night_energy = 0.0;
uniform vec3 night_tint : source_color = vec3(0.24, 0.88, 0.48);

// Up to 4 active MFD / LCD screen UV rects: [u0, v0, u1, v1] (zeros = unused)
uniform vec4 mfd_rects[4];
uniform float mfd_brightness = 0.0;

float _in_rect(vec2 uv, vec4 r) {
	float active = step(0.001, (r.z - r.x) * (r.w - r.y));
	float ix = step(r.x, uv.x) * step(uv.x, r.z);
	float iy = step(r.y, uv.y) * step(uv.y, r.w);
	return active * ix * iy;
}

void fragment() {
	vec4 tex = texture(panel_tex, UV);
	vec3 col = tex.rgb;

	float in_mfd = clamp(
		_in_rect(UV, mfd_rects[0]) +
		_in_rect(UV, mfd_rects[1]) +
		_in_rect(UV, mfd_rects[2]) +
		_in_rect(UV, mfd_rects[3]),
		0.0, 1.0
	);

	float maxc_lin = max(col.r, max(col.g, col.b));
	float minc_lin = min(col.r, min(col.g, col.b));
	float sat = (maxc_lin - minc_lin) / max(maxc_lin, 0.0005);

	// 1. Linear-space material zone classification (non-MFD areas)
	float well_mask = (1.0 - smoothstep(0.0025, 0.0050, maxc_lin)) * (1.0 - in_mfd);
	float krinkle_mask = smoothstep(0.0050, 0.0070, maxc_lin) * (1.0 - smoothstep(0.024, 0.032, maxc_lin)) * (1.0 - in_mfd);
	float frame_mask = smoothstep(0.028, 0.042, maxc_lin) * (1.0 - smoothstep(0.08, 0.14, maxc_lin)) * (1.0 - in_mfd);
	float lit_mask = smoothstep(0.12, 0.22, maxc_lin) * (1.0 - in_mfd);
	float paint_mask = clamp((1.0 - well_mask) * (1.0 - lit_mask * 0.72) * (1.0 - in_mfd), 0.0, 1.0);

	// 2. Micro-krinkle normal perturbation (disabled inside dial wells & LCD screens)
	vec2 guv = UV * grain_scale;
	float h0 = texture(grain_tex, guv).r;
	float hx = texture(grain_tex, guv + vec2(0.004, 0.0)).r;
	float hy = texture(grain_tex, guv + vec2(0.0, 0.004)).r;

	float bump_weight = clamp(krinkle_mask * 1.05 + frame_mask * 0.58 + paint_mask * 0.32 * (1.0 - krinkle_mask - frame_mask), 0.0, 1.1) * (1.0 - well_mask) * (1.0 - in_mfd);
	vec3 n_detail = normalize(vec3(
		(h0 - hx) * grain_strength * 7.2 * bump_weight,
		(h0 - hy) * grain_strength * 7.2 * bump_weight,
		1.0
	));
	NORMAL_MAP = n_detail * 0.5 + 0.5;
	NORMAL_MAP_DEPTH = clamp(0.90 * bump_weight, 0.0, 1.0);

	// 3. Glare-shield overhang shadow + perimeter housing contact AO
	float top_ao = mix(1.0 - top_shadow, 1.0, smoothstep(0.0, 0.22, UV.y));
	float sx = min(UV.x, 1.0 - UV.x);
	float sy = min(UV.y, 1.0 - UV.y);
	float border_ao = mix(1.0 - edge_ao, 1.0, smoothstep(0.0, 0.055, min(sx, sy)));
	float ao = mix(top_ao * border_ao, 1.0, in_mfd);

	float micro = (h0 - 0.5) * 0.036 * (frame_mask * 0.8 + krinkle_mask * 0.45);
	vec3 shaded_col = mix(
		clamp(col + vec3(micro), vec3(0.0), vec3(1.0)) * mix(1.0, ao, paint_mask * 0.85 + 0.15),
		col,
		in_mfd
	);

	// 4. PBR Roughness / Metallic
	float target_rough = mix(base_roughness, 0.72 + (h0 - 0.5) * 0.08, krinkle_mask);
	target_rough = mix(target_rough, 0.58 + (h0 - 0.5) * 0.07, frame_mask);
	target_rough = mix(target_rough, 0.42, well_mask);
	target_rough = mix(target_rough, 0.14, in_mfd);

	float target_metal = mix(base_metallic, 0.08, krinkle_mask);
	target_metal = mix(target_metal, 0.20, frame_mask);
	target_metal *= (1.0 - well_mask);
	target_metal = mix(target_metal, 0.02, in_mfd);

	float ndv = clamp(dot(normalize(NORMAL), normalize(VIEW)), 0.0, 1.0);
	float fres = pow(1.0 - ndv, 4.0);

	ALBEDO = shaded_col;
	ROUGHNESS = clamp(target_rough - fres * 0.04, 0.12, 0.94);
	METALLIC = clamp(target_metal, 0.0, 0.45);
	SPECULAR = mix(mix(0.36, 0.46, frame_mask) * (1.0 - well_mask * 0.35), 0.62, in_mfd);
	AO = ao;

	// 5. Zero-floor cold-and-dark emission + calibrated day/night/MFD emission (< 0.85 night peak)
	float eff_energy = max(night_energy, backlight_energy);
	vec3 eff_tint = (night_energy >= backlight_energy && night_energy > 0.001) ? night_tint : backlight_tint;
	vec3 tinted_lit = mix(col * eff_tint, col, clamp(sat * 0.78, 0.0, 0.85));
	float night_k = clamp(night_energy * 2.0, 0.0, 1.0);
	vec3 em_day = col * (max(0.0, emission_base) * (1.0 - night_k * 0.90) * (0.04 + 1.05 * lit_mask));
	vec3 em_night = tinted_lit * clamp(eff_energy, 0.0, 0.84) * (0.90 * lit_mask);
	vec3 em_mfd = col * max(0.0, mfd_brightness);

	EMISSION = mix(em_day + em_night, em_mfd, in_mfd);
}
