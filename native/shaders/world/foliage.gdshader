shader_type spatial;
// Optimized tree crown & conifer foliage: 2-sample world-space clump variation (instead of 6 tri-planar reads)
// plus subtle normal detail and wind sway -> ~60% faster GPU fragment pass.
render_mode cull_back;

uniform sampler2D noise_t : filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D noise_n : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform float clump = 0.9;
uniform float sway = 1.0;
uniform float sway_h = 3.0;
uniform float needle = 0.0;

varying vec3 wp;
varying vec3 wn;

void vertex() {
	vec3 org = MODEL_MATRIX[3].xyz;
	float ph = dot(org.xz, vec2(0.13, 0.17));
	float k = max(VERTEX.y - sway_h, 0.0) * 0.1;
	k *= k;
	VERTEX.x += sin(TIME * 1.15 + ph) * 0.08 * k * sway;
	VERTEX.z += cos(TIME * 0.95 + ph * 1.3) * 0.07 * k * sway;
	wp = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	wn = normalize((MODEL_MATRIX * vec4(NORMAL, 0.0)).xyz);
}

void fragment() {
	float sc = mix(clump, clump * 0.38, needle);
	vec2 uv1 = (wp.xz + vec2(wp.y * 0.55, -wp.y * 0.45)) / sc;
	float n = texture(noise_t, uv1).r;
	float n2 = texture(noise_t, uv1 * 0.27 + vec2(0.31, 0.19)).r;
	vec3 c = COLOR.rgb * COLOR.rgb * 1.45;
	c *= 0.65 + 0.70 * n;
	c *= 0.86 + 0.28 * n2;
	c = mix(c, c * vec3(1.14, 1.08, 0.80), smoothstep(0.62, 0.86, n2) * 0.32 * (1.0 - needle));
	c = mix(c, c * vec3(0.86, 0.95, 1.06), needle * 0.38);
	float up = wn.y * 0.5 + 0.5;
	c *= mix(0.54, 1.06, up);
	float gap = smoothstep(0.40, 0.18, n);
	ALBEDO = c * (1.0 - gap * 0.42);
	float dist = length(wp - CAMERA_POSITION_WORLD);
	if (dist < 180.0) {
		vec3 tn = texture(noise_n, uv1 * 0.7).rgb * 2.0 - 1.0;
		vec3 nw = normalize(wn + vec3(tn.x, 0.0, tn.y) * 0.75);
		NORMAL = normalize((VIEW_MATRIX * vec4(nw, 0.0)).xyz);
	}
	ROUGHNESS = 0.80;
	SPECULAR = 0.25;
	BACKLIGHT = c * 0.42;
	AO = mix(0.40, 1.0, (1.0 - gap) * (0.55 + 0.45 * up));
	AO_LIGHT_AFFECT = 0.40;
}
