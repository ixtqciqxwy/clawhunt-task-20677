// SPDX-License-Identifier: MIT
import { useCallback, useEffect, useState } from "react";
import { Buoy, fetchBuoys, submitSwap, uploadBeaconLogs } from "./apiClient";

export default function BuoyBoard(): JSX.Element {
  const [buoys, setBuoys] = useState<Buoy[]>([]);
  const [page, setPage] = useState(1);
  const [selected, setSelected] = useState<Buoy | null>(null);
  const [volts, setVolts] = useState("");
  const [servicedAt, setServicedAt] = useState("");

  const load = useCallback(async (nextPage: number) => {
    const data = await fetchBuoys(nextPage, 20);
    setBuoys(data.items);
    setPage(nextPage);
  }, []);

  useEffect(() => {
    void load(1);
  }, [load]);

  return (
    <main>
      <h1>Lighthouse Buoy Maintenance Console</h1>
      <p>Page {page}</p>
      <table>
        <thead>
          <tr>
            <th>Code</th>
            <th>Sector</th>
            <th>State</th>
            <th>Cell volts</th>
            <th>Serviced at</th>
          </tr>
        </thead>
        <tbody>
          {buoys.map((buoy) => (
            <tr key={buoy.id}>
              <td>{buoy.code}</td>
              <td>{buoy.sector}</td>
              <td>{buoy.buoyState}</td>
              <td>{buoy.cellVolts}</td>
              <td>{buoy.servicedAt}</td>
              <td>
                <button type="button" onClick={() => setSelected(buoy)}>
                  Service
                </button>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
      <button type="button" onClick={() => void load(page + 1)}>
        Next page
      </button>
      {selected && (
        <section>
          <h2>Battery swap for {selected.code}</h2>
          <input value={volts} onChange={(e) => setVolts(e.target.value)} />
          <input
            type="datetime-local"
            value={servicedAt}
            onChange={(e) => setServicedAt(e.target.value)}
          />
          <button
            type="button"
            onClick={() =>
              void submitSwap(selected.id, Number(volts), servicedAt)
            }
          >
            Record battery swap
          </button>
        </section>
      )}
      <input
        type="file"
        accept=".csv"
        onChange={(e) => {
          const file = e.target.files?.[0];
          if (file) void uploadBeaconLogs(file);
        }}
      />
    </main>
  );
}
