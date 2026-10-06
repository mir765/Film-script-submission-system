# Semantic CSS color variable converter for template styles
import os
import re

TEMPLATES_DIR = r"d:\IMCA\SEM 6\project1\pages\templates\pages"

def smart_replace(match):
    prop = match.group(1).lower()
    value = match.group(2)
    # the entire match string
    full_match = match.group(0)
    
    # We want to replace hex codes inside 'value' based on 'prop'
    
    # helper to check if property is a background vs generic color
    is_bg = 'background' in prop
    is_text = prop.strip() == 'color'
    is_border = 'border' in prop or 'shadow' in prop
    
    # Color mappings
    bg_dark = ['#020617', '#0f172a', '#111827', '#000000', 'black']
    bg_surface = ['#ffffff', '#f8fafc', 'white', '#f1f5f9', '#e0f2fe', '#eff6ff', '#f9fafb'] # light backgrounds become surface in dark mode
    bg_elevated = ['#1e293b', '#334155', '#1f2937','rgba(255,255,255,0.08)','rgba(255,255,255,0.15)']

    text_main = ['#1e293b', '#0f172a', '#111827', 'black', '#ffffff', '#f8fafc', 'white', '#e5e7eb', '#334155']
    text_muted = ['#475569', '#94a3b8', '#64748b', '#cbd5f5', '#cbd5e1', '#9ca3af']

    accent_primary = ['#38bdf8', '#60a5fa', '#3b82f6', '#93c5fd', '#a5b4fc']
    accent_secondary = ['#2563eb', '#1d4ed8', '#1e40af', '#6366f1', '#4338ca']

    success = ['#22c55e', '#16a34a']
    danger = ['#ef4444']

    def replace_hex(val):
        val_lower = val.lower().replace(" ", "")
        
        # Accents are universal whether text or bg
        for c in accent_primary:
            if c in val_lower: return val_lower.replace(c, 'var(--accent-primary)')
        for c in accent_secondary:
            if c in val_lower: return val_lower.replace(c, 'var(--accent-secondary)')
        for c in success:
            if c in val_lower: return val_lower.replace(c, 'var(--color-success)')
        for c in danger:
            if c in val_lower: return val_lower.replace(c, 'var(--color-danger)')

        if is_bg:
            for c in bg_dark:
                if c in val_lower: return val_lower.replace(c, 'var(--bg-main)')
            for c in bg_surface:
                # Need word boundary for 'white' and others? Just exact match or substring
                # To be safe with words like 'white':
                if c == 'white' and re.search(r'\bwhite\b', val_lower):
                     return re.sub(r'\bwhite\b', 'var(--bg-surface)', val_lower)
                elif c in val_lower and c.startswith('#'):
                     return val_lower.replace(c, 'var(--bg-surface)')
            for c in bg_elevated:
                if c in val_lower: return val_lower.replace(c, 'var(--bg-surface-elevated)')

        if is_text:
            for c in text_main:
                if c == 'white' and re.search(r'\bwhite\b', val_lower):
                     return re.sub(r'\bwhite\b', 'var(--text-main)', val_lower)
                elif c == 'black' and re.search(r'\bblack\b', val_lower):
                     return re.sub(r'\bblack\b', 'var(--text-main)', val_lower)
                elif c in val_lower and c.startswith('#'):
                     return val_lower.replace(c, 'var(--text-main)')
            for c in text_muted:
                if c in val_lower: return val_lower.replace(c, 'var(--text-muted)')

        if is_border:
            # any hex in border usually becomes a glass border or slightly elevated
            # Let's just catch some known ones
            for c in ['#e2e8f0', '#cbd5f5', '#1f2937']:
                if c in val_lower: return val_lower.replace(c, 'var(--border-color)')

        return val # unchanged

    # Parse out all color-like words/hexes inside the value
    new_value = value
    
    # Find all hexes
    hexes = re.findall(r'#[0-9a-fA-F]{3,6}', value)
    words = re.findall(r'\b(?:white|black)\b', value, re.IGNORECASE)
    rgbas = re.findall(r'rgba\([^)]+\)', value, re.IGNORECASE)
    
    for h in set(hexes + words + rgbas):
        replaced = replace_hex(h)
        if replaced != h:
            new_value = new_value.replace(h, replaced)

    return f"{match.group(1)}:{new_value}"

def process_file(filepath):
    with open(filepath, 'r', encoding='utf-8') as f:
        content = f.read()

    style_pattern = re.compile(r'<style>(.*?)</style>', re.DOTALL | re.IGNORECASE)
    
    def replacer(match):
        style_content = match.group(1)
        # Find all CSS property-value pairs inside the style block
        # Example: background: #ffffff;
        # Wait, regex for property: value
        property_pattern = re.compile(r'([\w-]+)\s*:\s*([^;}]+)', re.IGNORECASE)
        new_style = property_pattern.sub(smart_replace, style_content)
        return f'<style>{new_style}</style>'

    new_content = style_pattern.sub(replacer, content)

    if new_content != content:
        with open(filepath, 'w', encoding='utf-8') as f:
            f.write(new_content)
        print(f"Updated: {os.path.basename(filepath)}")
    else:
        print(f"No changes styling: {os.path.basename(filepath)}")

if __name__ == '__main__':
    count = 0
    for file in os.listdir(TEMPLATES_DIR):
        if file.endswith('.html'):
            process_file(os.path.join(TEMPLATES_DIR, file))
            count += 1
    print(f"Processed {count} HTML files.")
