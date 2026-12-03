# Punto d'ingresso per PyInstaller (non può importare moduli relativi direttamente)
from app.desktop import main

if __name__ == "__main__":
    main()
