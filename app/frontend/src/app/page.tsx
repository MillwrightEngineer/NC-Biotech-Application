async function getData() {
  const res = await fetch("http://127.0.0.1:8000/health");
  return res.json();
}

export default async function Home() {
  const data = await getData();

  return (
    <main>
      <h1>Backend Status:</h1>
      <pre>{JSON.stringify(data)}</pre>
    </main>
  );
}