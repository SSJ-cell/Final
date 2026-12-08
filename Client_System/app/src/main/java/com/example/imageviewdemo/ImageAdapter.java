package com.example.imageviewdemo;

import android.view.LayoutInflater;
import android.view.View;
import android.view.ViewGroup;
import android.widget.Button;
import android.widget.EditText;
import android.widget.ImageView;
import android.widget.TextView;

import androidx.recyclerview.widget.RecyclerView;

import java.util.List;

public class ImageAdapter extends RecyclerView.Adapter<ImageAdapter.ImageViewHolder> {

    public interface OnItemActionListener {
        void onSaveMemo(StudyItem item, String memo);
        void onToggleFalseAlarm(StudyItem item);
    }

    private List<StudyItem> itemList;
    private OnItemActionListener listener;

    public ImageAdapter(List<StudyItem> itemList, OnItemActionListener listener) {
        this.itemList = itemList;
        this.listener = listener;
    }

    @Override
    public ImageViewHolder onCreateViewHolder(ViewGroup parent, int viewType) {
        View view = LayoutInflater.from(parent.getContext()).inflate(R.layout.item_image, parent, false);
        return new ImageViewHolder(view);
    }

    @Override
    public void onBindViewHolder(ImageViewHolder holder, int position) {
        StudyItem item = itemList.get(position);
        holder.itemTitle.setText(item.title);
        holder.itemDate.setText("감지 시각: " + item.createdDate);
        holder.itemText.setText(item.text);
        if (item.bitmap != null) {
            holder.imageView.setImageBitmap(item.bitmap);
        }

        if (item.isFalseAlarm()) {
            holder.btnToggleFalseAlarm.setText("오탐 복구");
        } else {
            holder.btnToggleFalseAlarm.setText("오탐 제외");
        }

        holder.btnSaveMemo.setOnClickListener(v -> {
            String memo = holder.editItemMemo.getText().toString().trim();
            if (!memo.isEmpty() && listener != null) {
                listener.onSaveMemo(item, memo);
                holder.editItemMemo.setText("");
            }
        });

        holder.btnToggleFalseAlarm.setOnClickListener(v -> {
            if (listener != null) {
                listener.onToggleFalseAlarm(item);
            }
        });
    }

    @Override
    public int getItemCount() {
        return itemList.size();
    }

    public static class ImageViewHolder extends RecyclerView.ViewHolder {
        TextView itemTitle;
        TextView itemDate;
        TextView itemText;
        ImageView imageView;
        EditText editItemMemo;
        Button btnSaveMemo;
        Button btnToggleFalseAlarm;

        public ImageViewHolder(View itemView) {
            super(itemView);
            itemTitle = itemView.findViewById(R.id.itemTitle);
            itemDate = itemView.findViewById(R.id.itemDate);
            itemText = itemView.findViewById(R.id.itemText);
            imageView = itemView.findViewById(R.id.imageViewItem);
            editItemMemo = itemView.findViewById(R.id.editItemMemo);
            btnSaveMemo = itemView.findViewById(R.id.btnSaveMemo);
            btnToggleFalseAlarm = itemView.findViewById(R.id.btnToggleFalseAlarm);
        }
    }
}
