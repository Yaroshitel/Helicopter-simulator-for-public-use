shader_type spatial;
// Lightweight alpha-cutout shader for distant tree LODs and vineyards.
render_mode cull_disabled;

uniform sampler2D albedo_tex : source_color, filter_linear_mipmap_anisotropic, repeat_disable;
uniform sampler2D noise_t : filter_linear_mipmap, repeat_enable;
uniform float clump = 2.0;
uniform float needle = 0.0;

varying vec3 wp;
varying vec3 wn;

void vertex() {
	wp = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	wn = normalize((MODEL_MATRIX * vec4(NORMAL, 0.0)).xyz);
}

void fragment() {
	vec4 tex = texture(albedo_tex, UV);
	ALPHA = clamp(tex.a * 1.55, 0.0, 1.0);
	ALPHA_SCISSOR_THRESHOLD = 0.28;

	float sc = mix(clump, clump * 0.45, needle);
	float n = texture(noise_t, wp.xz / sc).r;
	vec3 c = tex.rgb * COLOR.rgb;
	c *= 0.84 + 0.30 * n;
	float up = wn.y * 0.5 + 0.5;
	c *= mix(0.68, 1.08, up);
	ALBEDO = c;
	ROUGHNESS = 0.85;
	SPECULAR = 0.2;
}
