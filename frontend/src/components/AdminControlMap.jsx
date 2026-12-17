import { MapContainer, TileLayer, Marker, Popup, useMap } from "react-leaflet";
import "leaflet/dist/leaflet.css";
import L from "leaflet";
import { useState, useEffect } from "react";

const hospitalIcon = L.divIcon({
  className: "",
  html: '<div style="display: inline-flex; align-items: center; justify-content: center; width: 28px; height: 28px; color: green; font-size: 18px; font-weight: bold; border-radius: 6px; line-height: 1;">✚</div>',
  iconSize: [18, 18],
  iconAnchor: [9, 9],
});

const createAmbIcon = (stale) =>
  L.divIcon({
    className: "",
    html: '<div style="font-size:36px; line-height:1;">🚑</div>',
    iconSize: [40, 40],
    iconAnchor: [20, 20],
  });

const ambIcon = createAmbIcon(false);
const staleAmbIcon = createAmbIcon(true);

const STALE_MS = 30000;

function isValid(lat, lon) {
  return Number.isFinite(Number(lat)) && Number.isFinite(Number(lon));
}

function getProvince(addr = "") {
  return addr.split(" ")[0] || "기타";
}

const regionCenters = {
  전체: { center: [36.5, 127.8], zoom: 7 },
  서울특별시: { center: [37.5665, 126.978], zoom: 11 },
  부산광역시: { center: [35.1796, 129.0756], zoom: 10 },
  대구광역시: { center: [35.8714, 128.6014], zoom: 10 },
  인천광역시: { center: [37.4563, 126.7052], zoom: 10 },
  광주광역시: { center: [35.1595, 126.8526], zoom: 10 },
  대전광역시: { center: [36.3504, 127.3845], zoom: 10 },
  울산광역시: { center: [35.5384, 129.3114], zoom: 10 },
  세종특별자치시: { center: [36.4801, 127.2892], zoom: 10 },
  경기도: { center: [37.4138, 127.5183], zoom: 9 },
  강원특별자치도: { center: [37.8228, 128.1555], zoom: 8 },
  충청북도: { center: [36.8, 127.7], zoom: 9 },
  충청남도: { center: [36.6, 126.8], zoom: 9 },
  전북특별자치도: { center: [35.7175, 127.153], zoom: 9 },
  전라남도: { center: [34.8679, 126.991], zoom: 8 },
  경상북도: { center: [36.4919, 128.8889], zoom: 8 },
  경상남도: { center: [35.4606, 128.2132], zoom: 8 },
  제주특별자치도: { center: [33.489, 126.4983], zoom: 9 },
  전남광주통합특별시: { center: [35.1667, 126.9167], zoom: 8 },
};

function MapMove({ center, zoom }){
  const map = useMap();

  useEffect(()=>{
    map.setView(center, zoom);
  }, [map,center,zoom]);
  return null;
}

export default function AdminControlMap({ ambs = {}, hospitals = [] }) {
  const [province, setProvince] = useState("전체");
  const now = Date.now();

  const provinces = ["전체", ...new Set(hospitals.map((h)=> getProvince(h.addr)))];
  const filteredHospitals = province === "전체"? hospitals: hospitals.filter((h) => getProvince(h.addr) === province);
  const filteredAmbs = province === "전체" ? Object.entries(ambs) : Object.entries(ambs).filter(([, a]) => getProvince(a.addr) === province);
  
  return (
    
        <>
      <div style={{ display: "flex", gap: 8, marginBottom: 8, flexWrap: "wrap" }}>
        <select value={province} onChange={(e)=> setProvince(e.target.value)} className="mb-2 rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm">
          {provinces.map((p)=>(
            <option key={p} value={p}>
              {p}
            </option>
          ))}
          </select>
      </div>

    <div style={{ display: "flex", gap: 12 }}>
    <div style={{ flex: 1, minWidth: 0 }}>
    <MapContainer center={[36.97, 127.93]} zoom={11} style={{ height: "600px", width: "100%" }}>
      <MapMove center={regionCenters[province].center} zoom={regionCenters[province].zoom} />
      <TileLayer
        url="https://tile.openstreetmap.org/{z}/{x}/{y}.png"
        attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap contributors</a>'
      />

      {filteredHospitals
          .filter((h) => h.location && isValid(h.location.lat, h.location.lon))
          .map((h) => (
            <Marker
              key={h._id}
              position={[Number(h.location.lat), Number(h.location.lon)]}
              icon={hospitalIcon}
            >
              <Popup>
                {h.name}
                <br />
                HospitalID: {h.hospitalid} <br />
                Addr: {h.addr} <br />
                Number: {h.number} <br />
                member : {h.is_member ? "회원" : "비회원"} <br />
                응급실: {h.er_count}
              </Popup>
            </Marker>
          ))}
      {filteredAmbs
          .filter(([, a]) => a && isValid(a.lat, a.lon))
          .map(([id, a]) => {
            const stale = a.updatedAt && now - new Date(a.updatedAt).getTime() > STALE_MS;
            const target = hospitals.find((h) => h.hospitalid === a.hospitalid);
            return (
              <Marker
                key={id}
                position={[Number(a.lat), Number(a.lon)]}
                icon={stale ? staleAmbIcon : ambIcon}
              >
                <Popup>
                  구급차 {id}
                  <br />
                  목적 병원: {target?.name ?? a.hospitalid ?? "-"}
                  <br />
                  목적 병원 주소: {a.addr} <br />
                  {stale ? "신호 끊김" : "정상"}
                </Popup>
              </Marker>
            );
          })}
      </MapContainer>
    </div>

      <aside
      className="rounded-lg border border-slate-300 bg-white"
      style={{ width: 300, height: 600, overflowY: "auto", flexShrink: 0 }}
    >
      <div className="border-b border-slate-200 px-3 py-2 text-sm font-semibold text-slate-800">
        구급차 {filteredAmbs.length}대
      </div>
      {filteredAmbs.length === 0 && (
        <div className="px-3 py-6 text-center text-sm text-slate-500">
          해당 지역에 구급차가 없습니다.
        </div>
      )}
      {filteredAmbs.map(([id, a]) => {
        const stale = a && a.updatedAt && now - new Date(a.updatedAt).getTime() > STALE_MS;
        const target = hospitals.find((h) => h.hospitalid === a?.hospitalid);
        return (
          <div key={id} className="border-b border-slate-100 px-3 py-2 text-sm">
            <div className="flex items-center justify-between">
              <span className="font-medium text-slate-900">🚑 구급차 번호: {id}</span>
              <span className={`rounded px-2 py-0.5 text-xs ${stale ? "bg-red-100 text-red-700" : "bg-green-100 text-green-700"}`}>
                {stale ? "신호 끊김" : "정상"}
              </span>
            </div>
            <div className="mt-1 truncate text-slate-600">
              목적 병원: {target?.name ?? a?.hospitalid ?? "-"}
            </div>
             <div className="text-xs mt-1 truncate text-slate-500">
              주소: {target?.addr ?? a?.hospitalid ?? "-"}
            </div>
             
          </div>
        );
      })}
    </aside>
    </div>
    </>
  );
}