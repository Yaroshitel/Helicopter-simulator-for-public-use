shader_type spatial;
render_mode blend_mix, depth_draw_opaque, cull_back, diffuse_burley, specular_schlick_ggx;

// Physically-based Robinson classic analog/mixed panel shader (R22 Beta II, R44 Raven II).
// Charcoal matte powder-coat crinkle (#1e2228 / #24282e), flat dark dial wells,
// and warm-amber post/edge-lit white markings (#ffba6e).
// Zero emission floor at cold-and-dark (emission_base = 0.0, backlight_energy = 0.0).

uniform sampler2D panel_tex : source_color, filter_linear_mipmap_anisotropic;
uniform sampler2D grain_tex : filter_linear_mipmap, repeat_enable;
uniform vec2 grain_scale = vec2(26.0, 14.0);
uniform float grain_strength = 0.55;
uniform float base_roughness = 0.70;
uniform float base_metallic = 0.12;
uniform float top_shadow = 0.34;
uniform float edge_ao = 0.18;
uniform float emission_base = 0.0;
uniform float backlight_energy = 0.0;
uniform vec3 backlight_tint : source_color = vec3(1.0, 0.7294, 0.4314);
uniform float night_energy = 0.0;
uniform vec3 night_tint : source_color = vec3(1.0, 0.7294, 0.4314);

void fragment() {
	vec4 tex = texture(panel_tex, UV);
	vec3 col = tex.rgb;

	float maxc_lin = max(col.r, max(col.g, col.b));
	float minc_lin = min(col.r, min(col.g, col.b));
	float sat = (maxc_lin - minc_lin) / max(maxc_lin, 0.0005);

	// 1. Linear-space zone masks
	float well_mask = 1.0 - smoothstep(0.0025, 0.0052, maxc_lin);
	float krinkle_mask = smoothstep(0.0052, 0.0080, maxc_lin) * (1.0 - smoothstep(0.028, 0.044, maxc_lin));
	float lit_mask = smoothstep(0.12, 0.22, maxc_lin);
	float paint_mask = clamp((1.0 - well_mask) * (1.0 - lit_mask * 0.72), 0.0, 1.0);

	// 2. Powder-coat crinkle normal perturbation (flat inside dial wells)
	vec2 guv = UV * grain_scale;
	float h0 = texture(grain_tex, guv).r;
	float hx = texture(grain_tex, guv + vec2(0.004, 0.0)).r;
	float hy = texture(grain_tex, guv + vec2(0.0, 0.004)).r;

	float bump_weight = clamp(krinkle_mask * 1.05 + paint_mask * 0.38 * (1.0 - krinkle_mask), 0.0, 1.1) * (1.0 - well_mask);
	vec3 n_detail = normalize(vec3(
		(h0 - hx) * grain_strength * 7.0 * bump_weight,
		(h0 - hy) * grain_strength * 7.0 * bump_weight,
		1.0
	));
	NORMAL_MAP = n_detail * 0.5 + 0.5;
	NORMAL_MAP_DEPTH = clamp(0.90 * bump_weight, 0.0, 1.0);

	// 3. Glare-shield overhang shadow + perimeter housing contact AO
	float top_ao = mix(1.0 - top_shadow, 1.0, smoothstep(0.0, 0.22, UV.y));
	float sx = min(UV.x, 1.0 - UV.x);
	float sy = min(UV.y, 1.0 - UV.y);
	float border_ao = mix(1.0 - edge_ao, 1.0, smoothstep(0.0, 0.055, min(sx, sy)));
	float ao = top_ao * border_ao;

	float micro = (h0 - 0.5) * 0.042 * (krinkle_mask * 0.8 + paint_mask * 0.3);
	vec3 shaded_col = clamp(col + vec3(micro), vec3(0.0), vec3(1.0)) * mix(1.0, ao, paint_mask * 0.85 + 0.15);

	// 4. PBR Roughness / Metallic
	float target_rough = mix(base_roughness, 0.74 + (h0 - 0.5) * 0.08, krinkle_mask);
	target_rough = mix(target_rough, 0.42, well_mask);

	float target_metal = mix(base_metallic, 0.08, krinkle_mask) * (1.0 - well_mask);

	float ndv = clamp(dot(normalize(NORMAL), normalize(VIEW)), 0.0, 1.0);
	float fres = pow(1.0 - ndv, 4.0);

	ALBEDO = shaded_col;
	ROUGHNESS = clamp(target_rough - fres * 0.04, 0.18, 0.94);
	METALLIC = clamp(target_metal, 0.0, 0.40);
	SPECULAR = mix(0.36, 0.42, krinkle_mask) * (1.0 - well_mask * 0.35);
	AO = ao;

	// 5. Warm-amber post/edge lighting (< 0.85 peak, strictly 0.0 at cold-and-dark)
	float eff_energy = max(night_energy, backlight_energy);
	vec3 eff_tint = (night_energy >= backlight_energy && night_energy > 0.001) ? night_tint : backlight_tint;
	vec3 tinted_lit = mix(col * eff_tint, col, clamp(sat * 0.78, 0.0, 0.85));
	float night_k = clamp(eff_energy * 2.0, 0.0, 1.0);
	vec3 em_day = col * (max(0.0, emission_base) * (1.0 - night_k * 0.90) * (0.04 + 1.05 * lit_mask));
	vec3 em_night = tinted_lit * clamp(eff_energy, 0.0, 0.84) * (0.90 * lit_mask);

	EMISSION = em_day + em_night;
}
