const BACKEND_UPLOAD_URL =
  process.env.BACKEND_UPLOAD_URL ?? "http://127.0.0.1:8000/upload";

export async function POST(request: Request) {
  try {
    let formData: FormData;
    try {
      formData = await request.formData();
    } catch {
      return Response.json(
        { error: "Could not parse upload. The file may be malformed or too large." },
        { status: 400 }
      );
    }

    const response = await fetch(BACKEND_UPLOAD_URL, {
      method: "POST",
      body: formData,
    });

    const responseText = await response.text();

    return new Response(responseText, {
      status: response.status,
      headers: {
        "content-type":
          response.headers.get("content-type") ?? "application/json",
      },
    });
  } catch {
    return Response.json(
      { error: "Could not reach the backend upload service." },
      { status: 502 }
    );
  }
}
