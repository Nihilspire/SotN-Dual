package org.json;

import java.util.ArrayList;

/** See JSONObject. */
public class JSONArray {
    private final ArrayList<Object> l = new ArrayList<>();
    public JSONArray() {}
    public JSONArray(java.util.Collection<?> c) { for (Object o : c) l.add(JSONObject.wrap(o)); }
    public JSONArray(String s) throws JSONException {
        Object o = new JSONObject.Reader(s).all();
        if (!(o instanceof JSONArray)) throw new JSONException("Value " + o + " cannot be converted to JSONArray");
        l.addAll(((JSONArray) o).l);
    }
    public JSONArray put(Object v) { l.add(v == null ? JSONObject.NULL : v); return this; }
    public JSONArray put(boolean v) { l.add(v); return this; }
    public JSONArray put(int v) { l.add(v); return this; }
    public JSONArray put(long v) { l.add(v); return this; }
    public JSONArray put(double v) throws JSONException { l.add(v); return this; }
    public int length() { return l.size(); }
    public Object opt(int i) { return i < 0 || i >= l.size() ? null : l.get(i); }
    public Object get(int i) throws JSONException { Object v = opt(i); if (v == null) throw new JSONException("Index " + i + " out of range [0.." + l.size() + ")"); return v; }
    public JSONObject getJSONObject(int i) throws JSONException { Object v = get(i); if (v instanceof JSONObject) return (JSONObject) v; throw new JSONException("Value at " + i + " is not an object"); }
    public String getString(int i) throws JSONException { return String.valueOf(get(i)); }
    public int getInt(int i) throws JSONException { Integer v = JSONObject.whole(get(i)); if (v == null) throw new JSONException("Value at " + i + " is not a number"); return v; }
    public JSONObject optJSONObject(int i) { Object v = opt(i); return v instanceof JSONObject ? (JSONObject) v : null; }
    public String optString(int i) { Object v = opt(i); return v == null ? "" : String.valueOf(v); }
    public int optInt(int i, int d) { Integer v = JSONObject.whole(opt(i)); return v == null ? d : v; }
    public double optDouble(int i, double d) { Object v = opt(i); return v instanceof Number ? ((Number) v).doubleValue() : d; }
    @Override public String toString() {
        StringBuilder b = new StringBuilder("[");
        for (Object o : l) { if (b.length() > 1) b.append(','); JSONObject.write(b, o); }
        return b.append(']').toString();
    }
}
