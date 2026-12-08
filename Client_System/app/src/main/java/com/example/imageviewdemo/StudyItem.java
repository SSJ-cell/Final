package com.example.imageviewdemo;

import android.graphics.Bitmap;

public class StudyItem {
    public int id;
    public String title;
    public String text;
    public String createdDate;
    public Bitmap bitmap;

    public StudyItem(int id, String title, String text, String createdDate, Bitmap bitmap) {
        this.id = id;
        this.title = title;
        this.text = text;
        this.createdDate = createdDate;
        this.bitmap = bitmap;
    }

    public boolean isFalseAlarm() {
        return (text != null && text.contains("[오탐]")) || (title != null && title.contains("[오탐]"));
    }
}
