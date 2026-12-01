import uuid
from datetime import datetime
from urllib.parse import quote, unquote

import boto3
from botocore.client import Config
from botocore.exceptions import BotoCoreError, ClientError
from flask import Flask, flash, redirect, render_template, request, url_for

S3_URL = "http://localhost:9000"
S3_USER = "rustfsuser"
S3_PASS = "rustfssecret123"
NAMA_BUCKET = "galeri-foto"
EKSTENSI = ["jpg", "jpeg", "png", "gif", "webp"]

app = Flask(__name__)
app.secret_key = "tugas-rustfs"
app.config["MAX_CONTENT_LENGTH"] = 10 * 1024 * 1024

storage = boto3.client(
    "s3",
    endpoint_url=S3_URL,
    aws_access_key_id=S3_USER,
    aws_secret_access_key=S3_PASS,
    region_name="us-east-1",
    config=Config(signature_version="s3v4", s3={"addressing_style": "path"}),
)


def cek_bucket():
    try:
        storage.head_bucket(Bucket=NAMA_BUCKET)
    except ClientError:
        storage.create_bucket(Bucket=NAMA_BUCKET)


def ambil_semua_foto():
    hasil = []
    respon = storage.list_objects_v2(Bucket=NAMA_BUCKET)
    for obj in respon.get("Contents", []):
        info = storage.head_object(Bucket=NAMA_BUCKET, Key=obj["Key"])
        meta = info.get("Metadata", {})
        hasil.append({
            "key": obj["Key"],
            "judul": unquote(meta.get("judul", "-")),
            "deskripsi": unquote(meta.get("deskripsi", "")),
            "tag": unquote(meta.get("tag", "")),
            "nama_asli": unquote(meta.get("nama-asli", obj["Key"])),
            "waktu": unquote(meta.get("waktu-upload", "")),
            "ukuran": round(obj["Size"] / 1024, 1),
            "url": storage.generate_presigned_url(
                "get_object",
                Params={"Bucket": NAMA_BUCKET, "Key": obj["Key"]},
                ExpiresIn=3600,
            ),
        })
    hasil.sort(key=lambda f: f["waktu"], reverse=True)
    return hasil


def cocok(foto, kata):
    teks = foto["judul"] + " " + foto["deskripsi"] + " " + foto["tag"] + " " + foto["nama_asli"]
    return kata.lower() in teks.lower()


@app.route("/")
def index():
    kata = request.args.get("cari", "").strip()
    daftar = []
    try:
        cek_bucket()
        daftar = ambil_semua_foto()
    except (BotoCoreError, ClientError) as e:
        flash("Gagal terhubung ke RustFS: " + str(e), "gagal")

    if kata:
        daftar = [f for f in daftar if cocok(f, kata)]

    return render_template("index.html", daftar=daftar, kata=kata, bucket=NAMA_BUCKET)


@app.route("/upload", methods=["POST"])
def upload():
    file = request.files.get("gambar")
    judul = request.form.get("judul", "").strip()
    deskripsi = request.form.get("deskripsi", "").strip()
    tag = request.form.get("tag", "").strip().lower()

    if not file or file.filename == "":
        flash("Gambar belum dipilih.", "gagal")
        return redirect(url_for("index"))

    ext = file.filename.rsplit(".", 1)[-1].lower()
    if ext not in EKSTENSI:
        flash("Format " + ext + " tidak didukung.", "gagal")
        return redirect(url_for("index"))

    if judul == "":
        judul = file.filename

    waktu = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    key = "foto-" + uuid.uuid4().hex[:10] + "." + ext

    try:
        storage.put_object(
            Bucket=NAMA_BUCKET,
            Key=key,
            Body=file.read(),
            ContentType=file.mimetype,
            Metadata={
                "judul": quote(judul),
                "deskripsi": quote(deskripsi),
                "tag": quote(tag),
                "nama-asli": quote(file.filename),
                "waktu-upload": quote(waktu),
            },
        )
        flash("Upload berhasil: " + judul + " disimpan sebagai " + key, "sukses")
    except (BotoCoreError, ClientError) as e:
        flash("Upload gagal: " + str(e), "gagal")

    return redirect(url_for("index"))


if __name__ == "__main__":
    app.run(debug=True, port=5001)