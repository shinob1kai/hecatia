//! Vereinfachter allokationsfreier INI-Parser-Prototyp.

#[derive(Debug, PartialEq)]
pub enum Line<'a> {
	Section(&'a str),
	Pair(&'a str, &'a str),
	Skip,
}

/// Parst eine einzelne Zeile ohne Heap-Allokation.
pub fn parse_line(line: &str) -> Line<'_> {
	let line = line.trim();
	if line.is_empty() || line.starts_with('#') || line.starts_with(';') {
		return Line::Skip;
	}
	if let Some(rest) = line.strip_prefix('[') {
		return match rest.strip_suffix(']') {
			Some(name) => Line::Section(name),
			None => Line::Skip,
		};
	}
	match line.split_once('=') {
		Some((k, v)) => Line::Pair(k.trim(), v.trim()),
		None => Line::Skip,
	}
}
