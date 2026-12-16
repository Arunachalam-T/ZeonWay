"""Save user-selected planner inputs only. Always replan with fresh directions."""
from contextlib import contextmanager
import json
import os
from pathlib import Path
import sqlite3
import httpx
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

from auth import require_session

router = APIRouter(prefix="/api/v1/saved-trips", tags=["saved trips"],
                   dependencies=[Depends(require_session)])
DB = Path(os.environ.get("LOCALAPPDATA",Path.home()/".local"/"share"))/"ZeonWay"/"trips.sqlite3"


class Place(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True,allow_inf_nan=False)
    name: str = Field(min_length=1,max_length=250)
    pin: str | None = Field(None,pattern="^[A-Za-z0-9]{6}$")
    point: tuple[float,float] | None = None

    @model_validator(mode="after")
    def validate_point(self):
        if bool(self.pin)==bool(self.point):
            raise ValueError("Select a place or a point")
        if self.point and (abs(self.point[0])>90 or abs(self.point[1])>180):
            raise ValueError("Invalid location")
        return self


class Bookmark(BaseModel):
    model_config = ConfigDict(extra="forbid",allow_inf_nan=False)
    origin: Place
    destination: Place
    vehicle: UUID
    soc: float = Field(ge=0,le=100)
    reserve: float = Field(ge=0,le=100)


@contextmanager
def database():
    DB.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
    db=sqlite3.connect(DB,timeout=3)
    try:
        with db:
            db.execute("""CREATE TABLE IF NOT EXISTS saved (
                owner TEXT NOT NULL, id TEXT PRIMARY KEY, payload TEXT NOT NULL,
                created TEXT DEFAULT CURRENT_TIMESTAMP)""")
            yield db
    finally:
        db.close()


def owner(request):
    _,user=request.app.state.accounts.current(request)
    return os.environ["SUPABASE_URL"].rstrip("/")+"/"+user.user_id


def cloud(request, method="GET", *, key=None, body=None):
    _,user=request.app.state.accounts.current(request)
    params={"select":"id,slot,payload,created"}
    if method=="GET":
        params.update(order="created.desc",limit="100")
    if key:
        params["id"]="eq."+str(key)
    headers={"apikey":os.environ["SUPABASE_ANON_KEY"],
             "Authorization":"Bearer "+user.token.get_secret_value(),
             "Prefer":"return=representation"}
    url=os.environ["SUPABASE_URL"].rstrip("/")+"/rest/v1/zeon_saved_routes"
    try:
        response=httpx.request(method,url,params=params,json=body,headers=headers,timeout=8)
        if response.status_code==401:
            raise HTTPException(401,"Please sign in again.")
        if response.status_code==409:
            raise HTTPException(409,"Trip collection changed. Retry saving.")
        if response.is_success:
            rows=response.json()
            if isinstance(rows,list):
                return rows
    except (ValueError,httpx.HTTPError):
        pass
    raise HTTPException(503,"Saved trips unavailable.")


@router.get("")
def trips(request:Request):
    if os.getenv("ZEON_TRIP_STORE")=="supabase":
        results=[]
        for row in cloud(request):
            try:
                data=Bookmark.model_validate(row["payload"])
            except ValidationError:
                continue
            results.append(dict(id=row["id"],created=row["created"],**data.model_dump(exclude_none=True)))
        return results
    uid=owner(request)
    with database() as db:
        rows=db.execute("SELECT id,payload,created FROM saved WHERE owner=? ORDER BY rowid DESC LIMIT 100",(uid,))
        return [dict(id=key,created=created,**json.loads(payload)) for key,payload,created in rows]


@router.post("",status_code=201)
def save(request:Request,form:Bookmark):
    if os.getenv("ZEON_TRIP_STORE")=="supabase":
        data=form.model_dump(mode="json",exclude_none=True)
        rows=cloud(request)
        for row in rows:
            if row["payload"]==data:
                return {"id":row["id"]}
        available=set(range(1,101))-{row["slot"] for row in rows}
        if not available:
            raise HTTPException(409,"Remove an older trip before saving another.")
        inserted=cloud(request,"POST",body={"slot":min(available),"payload":data})
        if not inserted:
            raise HTTPException(503,"Could not confirm saved trip.")
        return {"id":inserted[0]["id"]}
    uid=owner(request)
    payload=form.model_dump_json(exclude_none=True)
    with database() as db:
        db.execute("BEGIN IMMEDIATE")
        existing=db.execute("SELECT id FROM saved WHERE owner=? AND payload=?",(uid,payload)).fetchone()
        if existing:
            return {"id":existing[0]}
        if db.execute("SELECT COUNT(*) FROM saved WHERE owner=?",(uid,)).fetchone()[0]>=100:
            raise HTTPException(409,"Remove an older trip before saving another.")
        key=str(uuid4())
        db.execute("INSERT INTO saved (owner,id,payload) VALUES (?,?,?)",(uid,key,payload))
        return {"id":key}


@router.post("/{key}/remove")
def remove(request:Request,key:UUID):
    if os.getenv("ZEON_TRIP_STORE")=="supabase":
        if not cloud(request,"DELETE",key=key):
            raise HTTPException(404,"Saved trip not found.")
        return {"removed":True}
    uid=owner(request)
    with database() as db:
        if not db.execute("DELETE FROM saved WHERE owner=? AND id=?",(uid,str(key))).rowcount:
            raise HTTPException(404,"Saved trip not found.")
    return {"removed":True}
