"""
Real-Time Stock Analytics Dashboard
Interactive Streamlit application for visualizing stock data and analytics
"""
import streamlit as st
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import pandas as pd
from datetime import datetime, timedelta
import redis
from streamlit_autorefresh import st_autorefresh
import sys
import os

# Add parent directory to path for imports
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.config import config
from src.storage import StorageManager


# Page configuration
st.set_page_config(
    page_title="Real-Time Stock Analytics",
    page_icon="📈",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom CSS for better styling
st.markdown("""
    <style>
    .main {
        padding: 0rem 1rem;
    }
    .stMetric {
        background-color: #f0f2f6;
        padding: 10px;
        border-radius: 5px;
    }
    .stAlert {
        padding: 10px;
    }
    h1 {
        color: #1f77b4;
        padding-bottom: 10px;
    }
    .status-indicator {
        display: inline-block;
        width: 12px;
        height: 12px;
        border-radius: 50%;
        margin-right: 8px;
    }
    .status-live {
        background-color: #00ff00;
        animation: pulse 2s infinite;
    }
    @keyframes pulse {
        0%, 100% { opacity: 1; }
        50% { opacity: 0.5; }
    }
    </style>
""", unsafe_allow_html=True)


@st.cache_resource
def init_storage():
    """Initialize storage manager (cached)"""
    return StorageManager()


def check_redis_connection():
    """Check if Redis is available"""
    try:
        redis_client = redis.Redis(
            host=config.REDIS_HOST,
            port=config.REDIS_PORT,
            db=config.REDIS_DB,
            decode_responses=True
        )
        redis_client.ping()
        return True
    except:
        return False


def get_stock_data(storage: StorageManager, symbol: str):
    """Get latest stock data for a symbol"""
    try:
        # Try cache first
        data = storage.get_cached_stock_data(symbol)
        if data:
            return data
        
        # Fallback to database
        historical = storage.get_historical_data(symbol, hours=1, limit=1)
        if historical:
            return historical[0]
        
        return None
    except Exception as e:
        st.error(f"Error fetching data for {symbol}: {str(e)}")
        return None


def create_price_chart(df: pd.DataFrame, symbol: str):
    """Create interactive price chart with moving averages"""
    fig = go.Figure()
    
    # Main price line
    fig.add_trace(go.Scatter(
        x=df['timestamp'],
        y=df['price'],
        name='Price',
        line=dict(color='#1f77b4', width=2),
        mode='lines'
    ))
    
    # Add moving averages if available
    if 'sma_20' in df.columns and df['sma_20'].notna().any():
        fig.add_trace(go.Scatter(
            x=df['timestamp'],
            y=df['sma_20'],
            name='SMA(20)',
            line=dict(color='#ff7f0e', width=1, dash='dash'),
            mode='lines'
        ))
    
    if 'sma_5' in df.columns and df['sma_5'].notna().any():
        fig.add_trace(go.Scatter(
            x=df['timestamp'],
            y=df['sma_5'],
            name='SMA(5)',
            line=dict(color='#2ca02c', width=1, dash='dot'),
            mode='lines'
        ))
    
    # Add Bollinger Bands if available
    if all(col in df.columns for col in ['bb_upper', 'bb_lower']):
        fig.add_trace(go.Scatter(
            x=df['timestamp'],
            y=df['bb_upper'],
            name='BB Upper',
            line=dict(color='lightgray', width=1),
            mode='lines',
            showlegend=False
        ))
        fig.add_trace(go.Scatter(
            x=df['timestamp'],
            y=df['bb_lower'],
            name='BB Lower',
            line=dict(color='lightgray', width=1),
            fill='tonexty',
            fillcolor='rgba(173, 216, 230, 0.2)',
            mode='lines',
            showlegend=False
        ))
    
    fig.update_layout(
        title=f"{symbol} Price Chart",
        xaxis_title="Time",
        yaxis_title="Price (USD)",
        hovermode='x unified',
        height=400,
        showlegend=True,
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1)
    )
    
    return fig


def create_volume_chart(df: pd.DataFrame, symbol: str):
    """Create volume bar chart"""
    fig = go.Figure()
    
    # Color bars based on price change
    colors = ['green' if df['price'].iloc[i] >= df['price'].iloc[i-1] else 'red' 
              if i > 0 else 'blue' for i in range(len(df))]
    
    fig.add_trace(go.Bar(
        x=df['timestamp'],
        y=df['volume'],
        name='Volume',
        marker_color=colors,
        opacity=0.6
    ))
    
    fig.update_layout(
        title=f"{symbol} Trading Volume",
        xaxis_title="Time",
        yaxis_title="Volume",
        height=250,
        showlegend=False
    )
    
    return fig


def create_rsi_chart(df: pd.DataFrame, symbol: str):
    """Create RSI indicator chart"""
    fig = go.Figure()
    
    if 'rsi' in df.columns and df['rsi'].notna().any():
        fig.add_trace(go.Scatter(
            x=df['timestamp'],
            y=df['rsi'],
            name='RSI',
            line=dict(color='purple', width=2),
            mode='lines'
        ))
        
        # Add overbought/oversold lines
        fig.add_hline(y=70, line_dash="dash", line_color="red", 
                      annotation_text="Overbought (70)")
        fig.add_hline(y=30, line_dash="dash", line_color="green", 
                      annotation_text="Oversold (30)")
        
        fig.update_layout(
            title=f"{symbol} RSI Indicator",
            xaxis_title="Time",
            yaxis_title="RSI",
            height=250,
            yaxis=dict(range=[0, 100])
        )
    
    return fig


def create_macd_chart(df: pd.DataFrame, symbol: str):
    """Create MACD indicator chart"""
    fig = make_subplots(rows=2, cols=1, row_heights=[0.7, 0.3], 
                        vertical_spacing=0.05, shared_xaxes=True)
    
    if 'macd' in df.columns and df['macd'].notna().any():
        # MACD line
        fig.add_trace(go.Scatter(
            x=df['timestamp'],
            y=df['macd'],
            name='MACD',
            line=dict(color='blue', width=2)
        ), row=1, col=1)
        
        # Signal line
        if 'macd_signal' in df.columns:
            fig.add_trace(go.Scatter(
                x=df['timestamp'],
                y=df['macd_signal'],
                name='Signal',
                line=dict(color='red', width=1)
            ), row=1, col=1)
        
        # Histogram
        if 'macd_histogram' in df.columns:
            colors = ['green' if val >= 0 else 'red' for val in df['macd_histogram']]
            fig.add_trace(go.Bar(
                x=df['timestamp'],
                y=df['macd_histogram'],
                name='Histogram',
                marker_color=colors,
                opacity=0.6
            ), row=2, col=1)
    
    fig.update_layout(
        title=f"{symbol} MACD Indicator",
        height=400,
        showlegend=True
    )
    fig.update_xaxes(title_text="Time", row=2, col=1)
    fig.update_yaxes(title_text="MACD", row=1, col=1)
    fig.update_yaxes(title_text="Histogram", row=2, col=1)
    
    return fig


def display_metrics(data: dict, col):
    """Display key metrics in columns"""
    with col:
        if data:
            # Price change color
            change = data.get('price_change_pct', 0)
            change_color = "normal" if change == 0 else ("inverse" if change < 0 else "off")
            
            st.metric(
                label="Current Price",
                value=f"${data.get('price', 0):.2f}",
                delta=f"{change:.2f}%" if change != 0 else None,
                delta_color=change_color
            )


def main():
    """Main dashboard application"""
    
    # Auto-refresh every 2 seconds
    st_autorefresh(interval=config.DASHBOARD_REFRESH_INTERVAL, key="data_refresh")
    
    # Initialize storage
    storage = init_storage()
    
    # Header
    col1, col2 = st.columns([3, 1])
    with col1:
        st.title("📈 Real-Time Stock Analytics Dashboard")
    with col2:
        is_live = check_redis_connection()
        status_html = f"""
        <div style='text-align: right; padding-top: 20px;'>
            <span class='status-indicator {"status-live" if is_live else ""}'></span>
            <span style='font-size: 14px;'>{'🟢 LIVE' if is_live else '🔴 OFFLINE'}</span>
        </div>
        """
        st.markdown(status_html, unsafe_allow_html=True)
    
    st.markdown(f"*Last updated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}*")
    st.markdown("---")
    
    # Check system status
    if not is_live:
        st.error("⚠️ Redis connection failed. Please ensure Redis server is running and producer/consumer services are active.")
        st.info("Run: `./setup.sh` then `./run.sh` to start all services")
        return
    
    # Sidebar
    with st.sidebar:
        st.header("⚙️ Settings")
        
        # Get available stocks
        available_stocks = config.get_stocks()
        
        # Stock selection
        selected_stocks = st.multiselect(
            "Select Stocks",
            options=available_stocks,
            default=available_stocks[:2] if len(available_stocks) >= 2 else available_stocks
        )
        
        # Time range
        time_range = st.selectbox(
            "Time Range",
            options=["1 Hour", "6 Hours", "24 Hours", "7 Days"],
            index=1
        )
        
        # Map time range to hours
        time_map = {"1 Hour": 1, "6 Hours": 6, "24 Hours": 24, "7 Days": 168}
        hours = time_map[time_range]
        
        st.markdown("---")
        
        # Show indicators
        show_rsi = st.checkbox("Show RSI", value=True)
        show_macd = st.checkbox("Show MACD", value=True)
        show_volume = st.checkbox("Show Volume", value=True)
        
        st.markdown("---")
        st.markdown("### 📊 System Info")
        
        # Get statistics
        for symbol in available_stocks:
            stats = storage.get_statistics(symbol)
            if stats:
                st.markdown(f"**{symbol}**: {stats['data_points']} data points")
    
    # Main content
    if not selected_stocks:
        st.warning("Please select at least one stock from the sidebar")
        return
    
    # Display metrics for selected stocks
    st.subheader("📊 Current Metrics")
    metric_cols = st.columns(len(selected_stocks))
    
    for idx, symbol in enumerate(selected_stocks):
        data = get_stock_data(storage, symbol)
        if data:
            with metric_cols[idx]:
                st.markdown(f"### {symbol}")
                change = data.get('price_change_pct', 0)
                delta_color = "normal" if change == 0 else ("inverse" if change < 0 else "off")
                
                st.metric(
                    label="Price",
                    value=f"${data.get('price', 0):.2f}",
                    delta=f"{change:.2f}%",
                    delta_color=delta_color
                )
                
                col_a, col_b = st.columns(2)
                with col_a:
                    st.metric("Volume", f"{data.get('volume', 0):,.0f}")
                with col_b:
                    if 'rsi' in data and data['rsi']:
                        st.metric("RSI", f"{data['rsi']:.1f}")
    
    st.markdown("---")
    
    # Display charts for each selected stock
    for symbol in selected_stocks:
        st.subheader(f"📈 {symbol} Analysis")
        
        # Get time series data
        time_series = storage.get_time_series(symbol, limit=500)
        
        if not time_series:
            # Fallback to database
            time_series = storage.get_historical_data(symbol, hours=hours, limit=500)
        
        if time_series:
            df = pd.DataFrame(time_series)
            df['timestamp'] = pd.to_datetime(df['timestamp'])
            df = df.sort_values('timestamp')
            
            # Filter by time range
            cutoff = datetime.now() - timedelta(hours=hours)
            df = df[df['timestamp'] >= cutoff]
            
            if len(df) > 0:
                # Price chart
                st.plotly_chart(create_price_chart(df, symbol), use_container_width=True)
                
                # Additional charts in columns
                col1, col2 = st.columns(2)
                
                with col1:
                    if show_volume:
                        st.plotly_chart(create_volume_chart(df, symbol), use_container_width=True)
                    if show_rsi:
                        st.plotly_chart(create_rsi_chart(df, symbol), use_container_width=True)
                
                with col2:
                    if show_macd:
                        st.plotly_chart(create_macd_chart(df, symbol), use_container_width=True)
                
                # Show latest analytics
                with st.expander(f"📊 {symbol} Latest Analytics"):
                    latest = df.iloc[-1]
                    
                    col1, col2, col3, col4 = st.columns(4)
                    
                    with col1:
                        st.markdown("**Moving Averages**")
                        if 'sma_5' in latest and pd.notna(latest['sma_5']):
                            st.write(f"SMA(5): ${latest['sma_5']:.2f}")
                        if 'sma_20' in latest and pd.notna(latest['sma_20']):
                            st.write(f"SMA(20): ${latest['sma_20']:.2f}")
                    
                    with col2:
                        st.markdown("**Momentum**")
                        if 'rsi' in latest and pd.notna(latest['rsi']):
                            rsi_val = latest['rsi']
                            rsi_status = "Oversold" if rsi_val < 30 else "Overbought" if rsi_val > 70 else "Neutral"
                            st.write(f"RSI: {rsi_val:.1f} ({rsi_status})")
                        if 'momentum_10' in latest and pd.notna(latest['momentum_10']):
                            st.write(f"Momentum: {latest['momentum_10']:.2f}%")
                    
                    with col3:
                        st.markdown("**Volatility**")
                        if 'volatility' in latest and pd.notna(latest['volatility']):
                            st.write(f"Volatility: {latest['volatility']:.2f}%")
                        if 'bb_upper' in latest and pd.notna(latest['bb_upper']):
                            st.write(f"BB Upper: ${latest['bb_upper']:.2f}")
                            st.write(f"BB Lower: ${latest['bb_lower']:.2f}")
                    
                    with col4:
                        st.markdown("**MACD**")
                        if 'macd' in latest and pd.notna(latest['macd']):
                            st.write(f"MACD: {latest['macd']:.2f}")
                        if 'macd_signal' in latest and pd.notna(latest['macd_signal']):
                            st.write(f"Signal: {latest['macd_signal']:.2f}")
                
                st.markdown("---")
            else:
                st.info(f"No data available for {symbol} in the selected time range")
        else:
            st.warning(f"No data available for {symbol}. Please ensure the producer is running.")


if __name__ == "__main__":
    main()