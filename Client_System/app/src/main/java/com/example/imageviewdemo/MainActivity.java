package com.example.imageviewdemo;

import android.graphics.Bitmap;
import android.graphics.BitmapFactory;
import android.os.AsyncTask;
import android.os.Bundle;
import android.view.View;
import android.widget.Button;
import android.widget.EditText;
import android.widget.TextView;
import android.widget.Toast;

import androidx.appcompat.app.AppCompatActivity;
import androidx.recyclerview.widget.LinearLayoutManager;
import androidx.recyclerview.widget.RecyclerView;

import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;

import java.io.BufferedReader;
import java.io.IOException;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.io.OutputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.text.SimpleDateFormat;
import java.util.ArrayList;
import java.util.Date;
import java.util.List;
import java.util.Locale;

/**
 * Client_System: 공부 중 스마트폰 딴짓 기록 & 실제 만진 횟수 비교 안드로이드 앱
 *
 * [수업 ch05 MainActivity(CloadImage) 구조 기반 + 교수님 피드백 반영]
 * 1. 서버(/api_root/Post/)에서 스마트폰 만짐 감지 이미지 및 시각 목록을 가져와 RecyclerView로 출력
 * 2. 사용자가 직접 센 '실제 만진 횟수(Actual Count)'를 입력하면
 *    서버에 기록된 'AI 감지 횟수(오탐 제외 유효 횟수)'와 비교하여 일치율(%)과 오차를 즉시 계산
 * 3. 각 감지 사진마다 [오탐 제외(책상 위 방치된 폰)] 또는 [한 줄 반성 메모]를 기록해 서버(/api_root/stats/)와 동기화
 */
public class MainActivity extends AppCompatActivity {

    TextView textView;
    TextView textCompareResult;
    EditText editServerUrl;
    EditText editActualCount;
    Button btnFilterToday;
    RecyclerView recyclerView;

    // 에뮬레이터 기본 호스트 주소 (화면 상단 입력창에서 PythonAnywhere URL 등으로 즉시 변경 가능)
    String site_url = "http://10.0.2.2:8001";
    // 보안 규칙 준수: 빌드 설정(BuildConfig) 또는 로그인 입력에서 주입받도록 구성
    String token = BuildConfig.API_TOKEN;

    CloadImage taskDownload;
    List<StudyItem> allItems = new ArrayList<>();
    List<StudyItem> displayedItems = new ArrayList<>();
    ImageAdapter adapter;
    boolean isTodayOnly = false;

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        setContentView(R.layout.activity_main);

        textView = findViewById(R.id.textView);
        textCompareResult = findViewById(R.id.textCompareResult);
        editServerUrl = findViewById(R.id.editServerUrl);
        editActualCount = findViewById(R.id.editActualCount);
        btnFilterToday = findViewById(R.id.btn_filter_today);
        recyclerView = findViewById(R.id.recyclerView);
        recyclerView.setLayoutManager(new LinearLayoutManager(this));

        adapter = new ImageAdapter(displayedItems, new ImageAdapter.OnItemActionListener() {
            @Override
            public void onSaveMemo(StudyItem item, String memo) {
                site_url = getCurrentServerUrl();
                item.text = item.text + " | 메모: " + memo;
                adapter.notifyDataSetChanged();
                new UpdatePostMetaTask().execute(String.valueOf(item.id), memo, null);
                Toast.makeText(getApplicationContext(), "메모가 저장되었습니다.", Toast.LENGTH_SHORT).show();
            }

            @Override
            public void onToggleFalseAlarm(StudyItem item) {
                site_url = getCurrentServerUrl();
                boolean nextFalseState = !item.isFalseAlarm();
                if (nextFalseState) {
                    item.text = "[오탐] " + item.text;
                } else {
                    item.text = item.text.replace("[오탐] ", "").replace("[오탐]", "");
                }
                adapter.notifyDataSetChanged();
                updateComparisonSummary();
                new UpdatePostMetaTask().execute(String.valueOf(item.id), "", String.valueOf(nextFalseState));
            }
        });
        recyclerView.setAdapter(adapter);
    }

    private String getCurrentServerUrl() {
        if (editServerUrl != null) {
            String input = editServerUrl.getText().toString().trim();
            if (!input.isEmpty()) {
                return input.endsWith("/") ? input.substring(0, input.length() - 1) : input;
            }
        }
        return site_url;
    }

    public void onClickDownload(View v) {
        site_url = getCurrentServerUrl();
        if (taskDownload != null && taskDownload.getStatus() == AsyncTask.Status.RUNNING) {
            taskDownload.cancel(true);
        }
        taskDownload = new CloadImage();
        taskDownload.execute(site_url + "/api_root/Post/");
        Toast.makeText(getApplicationContext(), "서버 동기화 중...", Toast.LENGTH_SHORT).show();
    }

    public void onClickFilterToday(View v) {
        isTodayOnly = !isTodayOnly;
        btnFilterToday.setText(isTodayOnly ? "전체 기록 보기" : "오늘 기록만 보기");
        applyFilterAndRefresh();
    }

    public void onClickCompareCount(View v) {
        site_url = getCurrentServerUrl();
        String actualStr = editActualCount.getText().toString().trim();
        try {
            int val = Integer.parseInt(actualStr);
            if (val < 0) {
                Toast.makeText(getApplicationContext(), "0 이상의 숫자를 입력해 주세요.", Toast.LENGTH_SHORT).show();
                return;
            }
        } catch (NumberFormatException e) {
            Toast.makeText(getApplicationContext(), "실제 만진 횟수를 올바른 숫자로 입력해 주세요.", Toast.LENGTH_SHORT).show();
            return;
        }
        updateComparisonSummary();
        new UpdatePostMetaTask().execute(null, null, null, actualStr);
        Toast.makeText(getApplicationContext(), "실제 만진 횟수와 비교를 완료했습니다.", Toast.LENGTH_SHORT).show();
    }

    private void applyFilterAndRefresh() {
        displayedItems.clear();
        String todayPrefix = new SimpleDateFormat("yyyy-MM-dd", Locale.KOREA).format(new Date());
        for (StudyItem item : allItems) {
            if (!isTodayOnly || (item.createdDate != null && item.createdDate.startsWith(todayPrefix))) {
                displayedItems.add(item);
            }
        }
        adapter.notifyDataSetChanged();
        updateComparisonSummary();
    }

    private void updateComparisonSummary() {
        int totalRecorded = displayedItems.size();
        int falseAlarmCount = 0;
        for (StudyItem item : displayedItems) {
            if (item.isFalseAlarm()) {
                falseAlarmCount++;
            }
        }
        int validRecorded = Math.max(0, totalRecorded - falseAlarmCount);

        int actualCount = validRecorded;
        try {
            String s = editActualCount.getText().toString().trim();
            if (!s.isEmpty()) {
                actualCount = Integer.parseInt(s);
            }
        } catch (NumberFormatException ignored) {
        }

        int diff = Math.abs(validRecorded - actualCount);
        double accuracy = 100.0;
        if (actualCount > 0) {
            accuracy = Math.max(0.0, (1.0 - ((double) diff / actualCount)) * 100.0);
        } else if (validRecorded > 0) {
            accuracy = 0.0;
        }

        textView.setText(String.format(Locale.KOREA,
                "전체 감지: %d건 (오탐 제외 유효 기록: %d회 / 오탐: %d건)",
                totalRecorded, validRecorded, falseAlarmCount));

        textCompareResult.setText(String.format(Locale.KOREA,
                "AI 기록: %d회 vs 실제 만짐: %d회 | 일치율: %.1f%% (오차 %d회)",
                validRecorded, actualCount, accuracy, diff));
    }

    private class CloadImage extends AsyncTask<String, Integer, List<StudyItem>> {
        private String errorMessage = null;

        @Override
        protected List<StudyItem> doInBackground(String... urls) {
            List<StudyItem> loadedList = new ArrayList<>();
            try {
                String apiUrl = urls[0];
                if (!apiUrl.startsWith("http://") && !apiUrl.startsWith("https://")) {
                    errorMessage = "올바른 서버 주소(http:// 또는 https://)를 입력하세요.";
                    return loadedList;
                }
                URL urlAPI = new URL(apiUrl);
                HttpURLConnection conn = (HttpURLConnection) urlAPI.openConnection();
                if (token != null && !token.isEmpty()) {
                    conn.setRequestProperty("Authorization", "Token " + token);
                }
                conn.setRequestMethod("GET");
                conn.setConnectTimeout(4000);
                conn.setReadTimeout(4000);

                int responseCode = conn.getResponseCode();
                if (responseCode == HttpURLConnection.HTTP_OK) {
                    InputStream is = conn.getInputStream();
                    BufferedReader reader = new BufferedReader(new InputStreamReader(is));
                    StringBuilder result = new StringBuilder();
                    String line;
                    while ((line = reader.readLine()) != null) {
                        result.append(line);
                    }
                    is.close();

                    String strJson = result.toString();
                    JSONArray aryJson;
                    if (strJson.trim().startsWith("{")) {
                        JSONObject rootObj = new JSONObject(strJson);
                        aryJson = rootObj.optJSONArray("results");
                        if (aryJson == null) aryJson = new JSONArray();
                    } else {
                        aryJson = new JSONArray(strJson);
                    }

                    for (int i = 0; i < aryJson.length(); i++) {
                        JSONObject postJson = (JSONObject) aryJson.get(i);
                        int id = postJson.optInt("id", i + 1);
                        String title = postJson.optString("title", "cell phone 감지");
                        String text = postJson.optString("text", "");
                        String createdDate = postJson.optString("created_date", "");
                        String imageUrl = postJson.optString("image", "");

                        Bitmap imageBitmap = null;
                        if (!imageUrl.isEmpty()) {
                            URL myImageUrl = new URL(imageUrl);
                            HttpURLConnection imgConn = (HttpURLConnection) myImageUrl.openConnection();
                            imgConn.setConnectTimeout(4000);
                            imgConn.setReadTimeout(4000);
                            InputStream imgStream = imgConn.getInputStream();
                            imageBitmap = BitmapFactory.decodeStream(imgStream);
                            imgStream.close();
                        }
                        loadedList.add(new StudyItem(id, title, text, createdDate, imageBitmap));
                    }
                } else {
                    errorMessage = "서버 응답 오류 (HTTP " + responseCode + ")";
                }
            } catch (IOException | JSONException e) {
                errorMessage = "서버 통신 실패: " + e.getMessage();
                e.printStackTrace();
            }
            return loadedList;
        }

        @Override
        protected void onPostExecute(List<StudyItem> items) {
            if (errorMessage != null) {
                textView.setText(errorMessage);
                Toast.makeText(getApplicationContext(), errorMessage, Toast.LENGTH_LONG).show();
                return;
            }
            allItems.clear();
            allItems.addAll(items);
            if (items.isEmpty()) {
                textView.setText("불러올 감지 기록이 없습니다.");
            } else {
                applyFilterAndRefresh();
            }
        }
    }

    private class UpdatePostMetaTask extends AsyncTask<String, Void, Void> {
        @Override
        protected Void doInBackground(String... params) {
            try {
                String postId = params.length > 0 ? params[0] : null;
                String memo = params.length > 1 ? params[1] : null;
                String isFalseAlarm = params.length > 2 ? params[2] : null;
                String actualCount = params.length > 3 ? params[3] : null;

                URL url = new URL(site_url + "/api_root/stats/");
                HttpURLConnection conn = (HttpURLConnection) url.openConnection();
                conn.setRequestMethod("POST");
                conn.setRequestProperty("Content-Type", "application/json; charset=UTF-8");
                if (token != null && !token.isEmpty()) {
                    conn.setRequestProperty("Authorization", "Token " + token);
                }
                conn.setDoOutput(true);

                JSONObject body = new JSONObject();
                if (postId != null) body.put("post_id", Integer.parseInt(postId));
                if (memo != null && !memo.isEmpty()) body.put("memo", memo);
                if (isFalseAlarm != null) body.put("is_false_alarm", Boolean.parseBoolean(isFalseAlarm));
                if (actualCount != null && !actualCount.isEmpty()) body.put("actual_count", Integer.parseInt(actualCount));

                OutputStream os = conn.getOutputStream();
                os.write(body.toString().getBytes("UTF-8"));
                os.close();
                conn.getResponseCode();
            } catch (Exception e) {
                e.printStackTrace();
            }
            return null;
        }
    }
}
