import asyncio
from services.traffic_service import execute_incident_snapshot

BOUNDS = {"min_x": 127.6573228, "max_x": 128.0958263,
          "min_y": 36.8152479, "max_y": 37.2025815}

async def main():
    n = await execute_incident_snapshot("테스트", BOUNDS)
    print("저장 완료:", n, "건")

if __name__ == "__main__":
    asyncio.run(main())