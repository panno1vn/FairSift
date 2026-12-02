import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter } from "react-router-dom";

import { LoiApi } from "./api/client";
import App from "./App";
import { NhaCungCapPhien } from "./phien";
import "./styles.css";

const qc = new QueryClient({
  defaultOptions: {
    queries: {
      // Không tự tải lại khi quay lại thẻ: mỗi lần đọc bảng xếp hạng là một bản ghi nhật ký.
      refetchOnWindowFocus: false,
      staleTime: 15_000,
      // Lỗi 4xx (không có quyền, không tìm thấy, dữ liệu sai) thử lại cũng vậy.
      retry: (lan, loi) => !(loi instanceof LoiApi && loi.maHttp < 500) && lan < 2,
    },
  },
});

createRoot(document.getElementById("goc")!).render(
  <StrictMode>
    <QueryClientProvider client={qc}>
      <BrowserRouter>
        <NhaCungCapPhien>
          <App />
        </NhaCungCapPhien>
      </BrowserRouter>
    </QueryClientProvider>
  </StrictMode>,
);
