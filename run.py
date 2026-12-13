from app import app
if __name__ == "__main__":
    # Listen on all interfaces so LAN clients can connect.
    app.run(host="0.0.0.0", port=5000, debug=False)
