"""localhost:8080 → web:80, để trình duyệt coi trang là "secure context" (cookie Secure lưu được qua HTTP)."""
import asyncio

async def noi(r, w):
    try:
        while d := await r.read(65536):
            w.write(d); await w.drain()
    except Exception:
        pass
    finally:
        w.close()

async def xu_ly(r1, w1):
    r2, w2 = await asyncio.open_connection("web", 80)
    await asyncio.gather(noi(r1, w2), noi(r2, w1))

async def main():
    s = await asyncio.start_server(xu_ly, "127.0.0.1", 8080)
    async with s:
        await s.serve_forever()

asyncio.run(main())
