import subprocess
import sys
from pathlib import Path

# --- Icon Creation ---
def create_icon():
    """Crée une icône .ico personnalisée pour l'application"""
    try:
        from PIL import Image, ImageDraw, ImageFont
    except ImportError:
        print("Pillow n'est pas installé. Installation...")
        subprocess.check_call([sys.executable, "-m", "pip", "install", "Pillow"])
        from PIL import Image, ImageDraw, ImageFont

    icon_path = Path("icon.ico")
    if icon_path.exists():
        print("✓ L'icône existe déjà.")
        return str(icon_path)

    print("Création de l'icône personnalisée...")
    try:
        size = 256
        img = Image.new('RGBA', (size, size), (0, 0, 0, 0))
        draw = ImageDraw.Draw(img)

        # Gradient background
        for y in range(size):
            color = (
                int(255 - (y / size) * 120),
                int(20 + (y / size) * 87),
                int(147 + (y / size) * 70)
            )
            draw.rectangle([(0, y), (size, y + 1)], fill=color)

        draw.ellipse([20, 20, 236, 236], fill=None, outline='white', width=8)

        # Text with shadow
        try:
            font = ImageFont.truetype("seguisb.ttf", 120)
        except IOError:
            font = ImageFont.load_default()

        draw.text((132, 132), "Sn", font=font, fill=(0, 0, 0, 100), anchor="mm")
        draw.text((128, 128), "Sn", font=font, fill='white', anchor="mm")

        # Lightning bolt
        lightning_points = [(128, 180), (110, 200), (130, 200), (115, 220), (140, 195), (125, 195)]
        draw.polygon(lightning_points, fill='#FFD700', outline='white')

        # Save as ICO with multiple sizes
        img.save(str(icon_path), 'ICO', sizes=[(16, 16), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])

        print(f"✓ Icône créée avec succès: {icon_path}")
        return str(icon_path)
    except Exception as e:
        print(f"⚠️ Erreur lors de la création de l'icône: {e}")
        return None

# --- Build Process ---
def build():
    """Lance le processus de build avec PyInstaller"""
    icon_path = create_icon()
    if not icon_path:
        print("❌ Build annulé car la création de l'icône a échoué.")
        return

    print("\n" + "="*60)
    print(" Lancement du build avec PyInstaller")
    print("="*60 + "\n")

    pyinstaller_command = [
        'pyinstaller',
        '--noconsole',
        '--onefile',
        '--name', 'SnTweaks',
        '--icon', icon_path,
        '--add-data', 'templates:templates',
        '--add-data', 'static:static',
        'app.py'
    ]

    try:
        subprocess.check_call(pyinstaller_command)
        print("\n" + "="*60)
        print("✅ Build terminé avec succès!")
        print(f" L'exécutable se trouve dans le dossier '{Path('dist').resolve()}'")
        print("="*60)
    except subprocess.CalledProcessError as e:
        print("\n" + "="*60)
        print(f"❌ Erreur durant le build PyInstaller: {e}")
        print("="*60)
    except FileNotFoundError:
        print("\n" + "="*60)
        print("❌ Erreur: 'pyinstaller' n'est pas trouvé.")
        print("   Veuillez l'installer avec: pip install pyinstaller")
        print("="*60)


if __name__ == '__main__':
    build()
