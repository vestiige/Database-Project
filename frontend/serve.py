# Run the frontend
import subprocess
PORT = 5500

print(f"Connect to http://localhost:{PORT}/index.html")
try:
    subprocess.run([
            "python",
            "-m",
            "http.server",
            str(PORT),
            "--directory",
            "frontend"
        ],
        check=True
    )
except KeyboardInterrupt:
    print("Stopped frontend")
