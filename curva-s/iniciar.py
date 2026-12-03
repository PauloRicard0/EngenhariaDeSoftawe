"""Compatibilidade: use o gerenciador único de instalação."""
from pcm_install import main
if __name__ == "__main__":
    import sys
    if sys.argv[1:]==["--open-browser"]: sys.argv.pop()
    main()
